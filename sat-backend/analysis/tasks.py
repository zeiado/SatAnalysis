"""
analysis/tasks.py

Celery task: perform_analysis
Orchestrates the full building analysis pipeline:
  1. Load building footprints from Microsoft GBF (or synthetic fallback)
  2. Project to local UTM for accurate area calculations
  3. Compute all metrics
  4. Classify size + land-use
  5. Build GeoJSON FeatureCollection
  6. Save result to AnalysisTask model
"""
import json
import logging
import math
from celery import shared_task

logger = logging.getLogger(__name__)


def _utm_epsg(lon: float, lat: float) -> int:
    """Return EPSG code for the UTM zone covering (lon, lat)."""
    zone = int((lon + 180) / 6) + 1
    return 32600 + zone if lat >= 0 else 32700 + zone


def _classify_size(area_m2: float) -> str:
    if area_m2 < 100:
        return 'small'
    if area_m2 <= 500:
        return 'medium'
    return 'large'


def _classify_land_use(area_m2: float) -> str:
    """Heuristic land-use from building footprint area."""
    if area_m2 < 80:
        return 'unknown'
    if area_m2 < 200:
        return 'residential'
    if area_m2 <= 800:
        return 'commercial'
    return 'industrial'


def _density_category(density_per_km2: float) -> str:
    if density_per_km2 < 200:
        return 'low'
    if density_per_km2 <= 500:
        return 'medium'
    return 'high'


@shared_task(bind=True, name='analysis.tasks.perform_analysis', max_retries=2)
def perform_analysis(self, task_id: str, geojson_polygon: dict, region_name: str = '', buildings_geojson: dict = None):
    """
    Main analysis Celery task.

    Args:
        task_id:          UUID str of the AnalysisTask record
        geojson_polygon:  GeoJSON geometry dict (Polygon or MultiPolygon)
        region_name:      Optional human label for the AOI
        buildings_geojson: Optional pre-fetched FeatureCollection of buildings
                           (fetched by browser from Overpass — bypasses data_loader)
    """
    from analysis.models import AnalysisTask

    import geopandas as gpd
    import pandas as pd
    import pyproj
    from shapely.geometry import shape, mapping
    from shapely.ops import transform as shapely_transform

    try:
        # ----------------------------------------------------------------
        # 1. Mark as processing
        # ----------------------------------------------------------------
        task = AnalysisTask.objects.get(pk=task_id)
        task.status = AnalysisTask.Status.PROCESSING
        task.save(update_fields=['status'])

        logger.info('[%s] Starting analysis for region "%s"', task_id, region_name)

        aoi_geom = shape(geojson_polygon)

        # ----------------------------------------------------------------
        # 2. Load building footprints
        #    - Use pre-fetched GeoJSON from browser if available (real OSM data)
        #    - Otherwise fall back to server-side data_loader (may be synthetic)
        # ----------------------------------------------------------------
        if buildings_geojson and buildings_geojson.get('features'):
            logger.info('[%s] Using %d pre-fetched buildings from browser (OSM/Overpass)',
                        task_id, len(buildings_geojson['features']))
            features = buildings_geojson['features']
            geometries = []
            for feat in features:
                try:
                    geom = shape(feat['geometry'])
                    if geom.is_valid and not geom.is_empty:
                        geometries.append(geom)
                except Exception:
                    continue
            gdf = gpd.GeoDataFrame(geometry=geometries, crs='EPSG:4326')

            # Clip to exact AOI polygon (removes any buildings whose centroid
            # slipped in from the bbox but lie outside the drawn boundary)
            try:
                aoi_gdf = gpd.GeoDataFrame(geometry=[aoi_geom], crs='EPSG:4326')
                gdf = gpd.clip(gdf, aoi_gdf)
                gdf = gdf[gdf.geometry.notna() & ~gdf.geometry.is_empty].reset_index(drop=True)
            except Exception as clip_err:
                logger.warning('[%s] clip failed (%s), using unclipped', task_id, clip_err)
        else:
            from buildings.data_loader import get_buildings_for_polygon
            logger.info('[%s] No pre-fetched buildings — calling data_loader', task_id)
            gdf = get_buildings_for_polygon(geojson_polygon)

        if gdf is None or gdf.empty:
            raise ValueError('No building footprints found within the specified area.')

        logger.info('[%s] Loaded %d building footprints', task_id, len(gdf))



        # ----------------------------------------------------------------
        # 3. Reproject to local UTM for accurate area (m²)
        # ----------------------------------------------------------------
        clon = (aoi_geom.bounds[0] + aoi_geom.bounds[2]) / 2
        clat = (aoi_geom.bounds[1] + aoi_geom.bounds[3]) / 2
        utm_epsg = _utm_epsg(clon, clat)

        gdf_utm = gdf.to_crs(epsg=utm_epsg)
        gdf_utm['area_m2'] = gdf_utm.geometry.area

        # AOI area in km²
        aoi_proj = pyproj.Transformer.from_crs('EPSG:4326', f'EPSG:{utm_epsg}', always_xy=True)
        aoi_geom_utm = shapely_transform(aoi_proj.transform, aoi_geom)
        aoi_area_km2 = round(aoi_geom_utm.area / 1e6, 4)

        # ----------------------------------------------------------------
        # 4. Compute aggregate metrics
        # ----------------------------------------------------------------
        total_buildings = len(gdf_utm)
        total_built_area_m2 = gdf_utm['area_m2'].sum()
        total_area_km2 = round(total_built_area_m2 / 1e6, 4)
        avg_building_size_m2 = round(total_built_area_m2 / total_buildings, 1)
        density_per_km2 = round(total_buildings / aoi_area_km2, 1) if aoi_area_km2 > 0 else 0

        # ----------------------------------------------------------------
        # 5. Size distribution
        # ----------------------------------------------------------------
        gdf_utm['size_class'] = gdf_utm['area_m2'].apply(_classify_size)
        size_counts = gdf_utm['size_class'].value_counts()
        size_distribution = {
            'small': int(size_counts.get('small', 0)),
            'medium': int(size_counts.get('medium', 0)),
            'large': int(size_counts.get('large', 0)),
        }

        # ----------------------------------------------------------------
        # 6. Land-use classification
        # ----------------------------------------------------------------
        gdf_utm['land_use'] = gdf_utm['area_m2'].apply(_classify_land_use)
        land_use_counts = gdf_utm['land_use'].value_counts()
        land_use = {
            'residential': int(land_use_counts.get('residential', 0)),
            'commercial': int(land_use_counts.get('commercial', 0)),
            'industrial': int(land_use_counts.get('industrial', 0)),
            'unknown': int(land_use_counts.get('unknown', 0)),
        }

        # ----------------------------------------------------------------
        # 7. Density zones (divide AOI bbox into 5 sub-zones)
        # ----------------------------------------------------------------
        density_zones = _compute_density_zones(gdf, aoi_geom, utm_epsg)

        # ----------------------------------------------------------------
        # 8. Build GeoJSON FeatureCollection (back in WGS84)
        # ----------------------------------------------------------------
        gdf_wgs = gdf_utm.to_crs(epsg=4326)
        gdf_wgs['density_category'] = gdf_utm['area_m2'].apply(
            lambda a: _density_category(total_buildings / aoi_area_km2 if aoi_area_km2 else 0)
        )

        # Cap features at 2000 to avoid massive payloads
        sample = gdf_wgs.head(2000)
        features = []
        for _, row in sample.iterrows():
            try:
                geom_json = mapping(row.geometry)
                props = {
                    'area_m2': round(row.get('area_m2', 0), 1),
                    'size_class': row.get('size_class', 'medium'),
                    'land_use': row.get('land_use', 'unknown'),
                    'category': row.get('density_category', 'medium'),
                }
                features.append({
                    'type': 'Feature',
                    'geometry': geom_json,
                    'properties': props,
                })
            except Exception:
                continue

        geojson_result = {'type': 'FeatureCollection', 'features': features}

        # ----------------------------------------------------------------
        # 9. Save result
        # ----------------------------------------------------------------
        result_json = {
            'task_id': task_id,
            'status': 'completed',
            'total_buildings': total_buildings,
            'total_area_km2': total_area_km2,
            'avg_building_size_m2': avg_building_size_m2,
            'density_per_km2': density_per_km2,
            'aoi_area_km2': aoi_area_km2,
            'size_distribution': size_distribution,
            'land_use': land_use,
            'density_zones': density_zones,
            'geojson': geojson_result,
        }

        task.status = AnalysisTask.Status.COMPLETED
        task.result_json = result_json
        task.save(update_fields=['status', 'result_json'])

        logger.info(
            '[%s] Analysis complete: %d buildings, %.2f km², %.1f bldgs/km²',
            task_id, total_buildings, aoi_area_km2, density_per_km2
        )
        return result_json

    except AnalysisTask.DoesNotExist:
        logger.error('[%s] AnalysisTask not found in DB', task_id)
        raise

    except Exception as exc:
        logger.exception('[%s] Analysis failed: %s', task_id, exc)
        try:
            task = AnalysisTask.objects.get(pk=task_id)
            task.status = AnalysisTask.Status.FAILED
            task.error_message = str(exc)
            task.save(update_fields=['status', 'error_message'])
        except Exception:
            pass
        raise


def _compute_density_zones(gdf_wgs: 'gpd.GeoDataFrame', aoi_geom, utm_epsg: int) -> list:
    """
    Divide the AOI bounding box into a 3×2 grid of named sub-zones
    and compute building counts + approximate density for each.
    """
    try:
        import geopandas as gpd
        from shapely.geometry import box as shapely_box

        minx, miny, maxx, maxy = aoi_geom.bounds
        midx = (minx + maxx) / 2
        midy = (miny + maxy) / 2

        zone_defs = [
            ('NW', shapely_box(minx, midy, midx, maxy)),
            ('NE', shapely_box(midx, midy, maxx, maxy)),
            ('Center', shapely_box(minx + (maxx - minx) * 0.25, miny + (maxy - miny) * 0.25,
                                    minx + (maxx - minx) * 0.75, miny + (maxy - miny) * 0.75)),
            ('SW', shapely_box(minx, miny, midx, midy)),
            ('SE', shapely_box(midx, miny, maxx, midy)),
        ]

        centroids = gdf_wgs.copy()
        centroids['centroid'] = centroids.geometry.centroid

        results = []
        for name, zone_geom in zone_defs:
            mask = centroids['centroid'].within(zone_geom)
            count = int(mask.sum())
            zone_area_km2 = zone_geom.area * (111 ** 2)  # rough conversion
            density = round(count / zone_area_km2, 1) if zone_area_km2 > 0 else 0
            results.append({'zone': name, 'density': density, 'count': count})

        return results

    except Exception as exc:
        logger.warning('Failed to compute density zones: %s', exc)
        return []

@shared_task(bind=True, name='analysis.tasks.perform_similarity', max_retries=1)
def perform_similarity(self, task_id: str, reference_geojson: dict, search_bbox: list):
    from analysis.models import SimilarityTask
    from analysis.geospatial_search import (
        parse_bbox_string, load_geojson_polygon, search_stac_for_imagery, 
        extract_signature_from_item, stream_and_calculate_similarity, DEFAULT_BANDS
    )
    import geopandas as gpd
    from shapely.geometry import shape
    import tempfile
    import os
    import base64

    try:
        task = SimilarityTask.objects.get(pk=task_id)
        task.status = SimilarityTask.Status.PROCESSING
        task.save(update_fields=['status'])

        logger.info('[%s] Starting Similarity Search', task_id)
        
        # 1. Prepare data
        ref_geom = shape(reference_geojson)
        ref_gdf = gpd.GeoDataFrame(geometry=[ref_geom], crs='EPSG:4326')
        ref_bounds = list(ref_gdf.total_bounds)
        
        target_start = '2023-01-01'
        target_end = '2023-12-31'
        cloud_cover = 10

        # 2. Phase 1: Locating imagery for Reference Signature
        logger.info('[%s] Phase 1: Reference Signature', task_id)
        ref_item = search_stac_for_imagery(ref_bounds, target_start, target_end, cloud_cover)
        signature = extract_signature_from_item(ref_item, ref_gdf, DEFAULT_BANDS)

        # 3. Phase 2: Locating imagery for Target Search Area
        logger.info('[%s] Phase 2: Target Search Area', task_id)
        search_item = search_stac_for_imagery(search_bbox, target_start, target_end, cloud_cover)

        # 4. Stream Target Area, Calculate Similarity
        tmp_tif = tempfile.NamedTemporaryFile(suffix='.tif', delete=False)
        tmp_tif.close() # Close immediately so Windows doesn't lock it
        
        try:
            sim_grid = stream_and_calculate_similarity(search_item, search_bbox, signature, DEFAULT_BANDS, tmp_tif.name)
            
            # 5. Optional Plotting to base64 for fast UI rendering
            import matplotlib.pyplot as plt
            import numpy as np
            import io
            
            logger.info('[%s] Generating plot...', task_id)
            plt.figure(figsize=(10, 8))
            masked_grid = np.ma.masked_where(sim_grid == -1.0, sim_grid)
            plt.imshow(masked_grid, cmap='viridis', vmin=0.5, vmax=1.0)
            plt.axis('off')
            plt.tight_layout(pad=0)
            
            buf = io.BytesIO()
            plt.savefig(buf, format='png', transparent=True, dpi=100)
            buf.seek(0)
            image_base64 = base64.b64encode(buf.read()).decode('utf-8')
            plt.close()
        finally:
            if os.path.exists(tmp_tif.name):
                try:
                    os.remove(tmp_tif.name)
                except Exception as e:
                    logger.warning(f"Could not remove tempfile {tmp_tif.name}: {e}")

        result_json = {
            'task_id': task_id,
            'status': 'completed',
            'image_base64': f'data:image/png;base64,{image_base64}',
            'bounds': [[search_bbox[1], search_bbox[0]], [search_bbox[3], search_bbox[2]]] # Leaflet format [ [lat1, lon1], [lat2, lon2] ]
        }

        task.status = SimilarityTask.Status.COMPLETED
        task.result_json = result_json
        task.save(update_fields=['status', 'result_json'])
        logger.info('[%s] Similarity Search complete', task_id)

        return result_json

    except SimilarityTask.DoesNotExist:
        logger.error('[%s] SimilarityTask not found', task_id)
        raise

    except Exception as exc:
        logger.exception('[%s] Similarity failed: %s', task_id, exc)
        try:
            task = SimilarityTask.objects.get(pk=task_id)
            task.status = SimilarityTask.Status.FAILED
            task.error_message = str(exc)
            task.save(update_fields=['status', 'error_message'])
        except Exception:
            pass
        raise

