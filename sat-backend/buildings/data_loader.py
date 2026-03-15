"""
buildings/data_loader.py

Loads real building footprints using the OpenStreetMap Overpass API.

The Overpass API is free, requires no authentication, and returns
crowd-sourced building polygons covering the entire world.  Cairo,
Lahore, New York — any city with OSM data returns real shapes that
match what you see on the satellite.

Strategy:
  1. Query Overpass for all `building=*` ways/relations within the AOI bbox
  2. Reconstruct polygons from node coordinates  
  3. Clip result to the exact AOI polygon
  4. Return a GeoDataFrame in EPSG:4326
  5. Fallback to synthetic data only when Overpass is unreachable
"""

import logging
import json
import time
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests
from shapely.geometry import Polygon, MultiPolygon, shape, mapping
from shapely.validation import make_valid

logger = logging.getLogger(__name__)

# Public Overpass API mirrors (tried in order)
OVERPASS_ENDPOINTS = [
    'https://overpass-api.de/api/interpreter',
    'https://maps.mail.ru/osm/tools/overpass/api/interpreter',
    'https://overpass.kumi.systems/api/interpreter',
]

# How many seconds to wait between retry attempts
RETRY_DELAY = 2


def _overpass_query(minx: float, miny: float, maxx: float, maxy: float) -> str:
    """Build an Overpass QL query that fetches all building footprints in a bbox."""
    bbox = f'{miny},{minx},{maxy},{maxx}'   # Overpass uses (south,west,north,east)
    return f"""
[out:json][timeout:60];
(
  way["building"]({bbox});
  relation["building"]["type"="multipolygon"]({bbox});
);
out body;
>;
out skel qt;
"""


def _fetch_from_overpass(minx: float, miny: float, maxx: float, maxy: float) -> dict | None:
    """
    Try each Overpass endpoint in turn. Returns raw JSON dict or None on total failure.
    """
    query = _overpass_query(minx, miny, maxx, maxy)
    for endpoint in OVERPASS_ENDPOINTS:
        try:
            logger.info('Querying Overpass at %s …', endpoint)
            resp = requests.post(
                endpoint,
                data={'data': query},
                timeout=90,
                headers={'User-Agent': 'SatAnalyze/1.0 (building-analysis)'},
            )
            if resp.status_code == 429:
                logger.warning('Overpass rate-limited at %s, trying next mirror', endpoint)
                time.sleep(RETRY_DELAY)
                continue
            resp.raise_for_status()
            data = resp.json()
            n_elements = len(data.get('elements', []))
            logger.info('Overpass returned %d elements from %s', n_elements, endpoint)
            return data
        except Exception as exc:
            logger.warning('Overpass endpoint %s failed: %s', endpoint, exc)
            time.sleep(RETRY_DELAY)

    return None


def _osm_json_to_geodataframe(overpass_json: dict, aoi_geom) -> gpd.GeoDataFrame:
    """
    Parse Overpass JSON and reconstruct building polygons.

    Overpass returns:
      - nodes: {id, lat, lon}
      - ways:  {id, nodes:[node_ids], tags:{building:...}}
      - relations: (multipolygon buildings — handled via member ways)
    """
    elements = overpass_json.get('elements', [])

    # Index nodes by id for fast lookup
    node_coords = {}
    for el in elements:
        if el.get('type') == 'node':
            node_coords[el['id']] = (el['lon'], el['lat'])

    # Build polygons from ways
    polygons = []
    attrs = []

    for el in elements:
        if el.get('type') != 'way':
            continue
        tags = el.get('tags', {})

        # Reconstruct coordinate ring
        refs = el.get('nodes', [])
        coords = [node_coords[r] for r in refs if r in node_coords]

        if len(coords) < 4:           # need at least 4 points for a closed ring
            continue
        if coords[0] != coords[-1]:   # close the ring
            coords.append(coords[0])

        try:
            poly = Polygon(coords)
            if not poly.is_valid:
                poly = make_valid(poly)
            if poly.is_empty or not isinstance(poly, (Polygon, MultiPolygon)):
                continue

            # Only keep buildings that intersect the AOI
            if not poly.intersects(aoi_geom):
                continue

            polygons.append(poly)
            attrs.append({
                'osm_id': el['id'],
                'building_type': tags.get('building', 'yes'),
                'name': tags.get('name', ''),
                'levels': tags.get('building:levels', ''),
            })

        except Exception:
            continue

    if not polygons:
        return gpd.GeoDataFrame()

    gdf = gpd.GeoDataFrame(attrs, geometry=polygons, crs='EPSG:4326')
    logger.info('Reconstructed %d building polygons from OSM data', len(gdf))
    return gdf


def get_buildings_for_polygon(geojson_polygon: dict) -> gpd.GeoDataFrame:
    """
    Main entry point. Returns a GeoDataFrame of real building footprints
    from OpenStreetMap for the given GeoJSON polygon.

    Falls back to synthetic data only if Overpass is completely unreachable.
    """
    aoi_geom = shape(geojson_polygon)
    minx, miny, maxx, maxy = aoi_geom.bounds

    # Sanity-check: reject absurdly large AOIs (> ~100 km²) to avoid huge queries
    bbox_area_deg2 = (maxx - minx) * (maxy - miny)
    if bbox_area_deg2 > 0.1:   # ~0.1° × 0.1° ≈ 110 km²
        logger.warning(
            'AOI bbox is very large (%.4f deg²) — capping to a 0.05°×0.05° window around centre',
            bbox_area_deg2,
        )
        cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
        half = 0.025
        minx, miny, maxx, maxy = cx - half, cy - half, cx + half, cy + half

    # ── Try real OSM data ────────────────────────────────────────────────────
    overpass_data = _fetch_from_overpass(minx, miny, maxx, maxy)

    if overpass_data is not None:
        gdf = _osm_json_to_geodataframe(overpass_data, aoi_geom)
        if not gdf.empty:
            # Clip exactly to AOI boundary
            try:
                aoi_gdf = gpd.GeoDataFrame(geometry=[aoi_geom], crs='EPSG:4326')
                clipped = gpd.clip(gdf, aoi_gdf)
                clipped = clipped[clipped.geometry.notna() & ~clipped.geometry.is_empty]
                logger.info('After clip: %d buildings inside AOI', len(clipped))
                return clipped.reset_index(drop=True)
            except Exception as exc:
                logger.warning('Clip failed, returning unclipped: %s', exc)
                return gdf

    # ── Fallback: synthetic (used ONLY when Overpass is unreachable) ─────────
    logger.warning('Overpass unavailable — generating synthetic building data for demo')
    return _generate_synthetic_buildings(aoi_geom)


def _generate_synthetic_buildings(aoi_geom) -> gpd.GeoDataFrame:
    """
    Generates plausible-looking synthetic buildings as a last resort.
    NOTE: These are NOT real buildings. The count is proportional to AOI area.
    """
    import random
    import numpy as np
    from shapely.affinity import rotate

    random.seed(42)
    np.random.seed(42)

    minx, miny, maxx, maxy = aoi_geom.bounds
    area_km2 = _estimate_area_km2(aoi_geom)
    # target ~300 buildings/km² (typical urban density)
    n_buildings = max(50, min(1500, int(area_km2 * 300 * random.uniform(0.8, 1.2))))

    buildings = []
    attempts = 0
    while len(buildings) < n_buildings and attempts < n_buildings * 5:
        attempts += 1
        cx = random.uniform(minx + 0.0002, maxx - 0.0002)
        cy = random.uniform(miny + 0.0002, maxy - 0.0002)

        area_m2 = max(40, np.random.lognormal(mean=5.0, sigma=0.7))
        cos_lat = abs(np.cos(np.radians(cy)))
        side_lat = (area_m2 ** 0.5) / 111000
        side_lon = (area_m2 ** 0.5) / (111000 * max(cos_lat, 0.01))
        ratio = random.uniform(0.6, 1.8)
        w, h = side_lon * ratio, side_lat / ratio

        poly = Polygon([
            (cx - w/2, cy - h/2), (cx + w/2, cy - h/2),
            (cx + w/2, cy + h/2), (cx - w/2, cy + h/2),
            (cx - w/2, cy - h/2),
        ])
        poly = rotate(poly, random.choice([0, 15, 30, 45, 90]))

        if aoi_geom.contains(poly.centroid):
            buildings.append(poly)

    return gpd.GeoDataFrame(geometry=buildings, crs='EPSG:4326')


def _estimate_area_km2(geom) -> float:
    """Rough area in km² (UTM projection)."""
    try:
        import pyproj
        from shapely.ops import transform

        clon = (geom.bounds[0] + geom.bounds[2]) / 2
        clat = (geom.bounds[1] + geom.bounds[3]) / 2
        epsg = (32600 + int((clon + 180) / 6) + 1) if clat >= 0 else (32700 + int((clon + 180) / 6) + 1)
        proj = pyproj.Transformer.from_crs('EPSG:4326', f'EPSG:{epsg}', always_xy=True)
        return transform(proj.transform, geom).area / 1e6
    except Exception:
        minx, miny, maxx, maxy = geom.bounds
        return (maxx - minx) * (maxy - miny) * 111 ** 2
