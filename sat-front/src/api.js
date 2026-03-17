import axios from 'axios';

const BASE_URL = import.meta.env.VITE_API_URL || '';

// ─── Overpass API (called from browser — no firewall restriction) ─────────────

const OVERPASS_ENDPOINTS = [
  'https://overpass-api.de/api/interpreter',
  'https://maps.mail.ru/osm/tools/overpass/api/interpreter',
  'https://overpass.kumi.systems/api/interpreter',
];

/**
 * Query Overpass directly from the browser for building footprints.
 * Returns a GeoJSON FeatureCollection or null on failure.
 */
export async function fetchBuildingsFromOverpass(geojson) {
  const coords = geojson.coordinates[0];
  const lats = coords.map((c) => c[1]);
  const lons = coords.map((c) => c[0]);
  const south = Math.min(...lats), north = Math.max(...lats);
  const west = Math.min(...lons), east = Math.max(...lons);

  // Limit AOI size to avoid overloading Overpass (max ~0.25° per side)
  const latSpan = north - south;
  const lonSpan = east - west;
  if (latSpan > 0.25 || lonSpan > 0.25) {
    const cx = (west + east) / 2, cy = (south + north) / 2;
    const half = 0.12;
    return fetchBuildingsFromOverpass({
      type: 'Polygon',
      coordinates: [[[cx-half, cy-half],[cx+half, cy-half],[cx+half, cy+half],[cx-half, cy+half],[cx-half, cy-half]]]
    });
  }

  const bbox = `${south},${west},${north},${east}`;
  const query = `[out:json][timeout:60];(way["building"](${bbox});relation["building"]["type"="multipolygon"](${bbox}););out body;>;out skel qt;`;

  for (const endpoint of OVERPASS_ENDPOINTS) {
    try {
      const res = await fetch(endpoint, {
        method: 'POST',
        body: new URLSearchParams({ data: query }),
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        signal: AbortSignal.timeout(60000),
      });
      if (!res.ok) continue;
      const data = await res.json();
      // Pass the AOI outer ring so osmJsonToGeojson can filter by it
      const aoiRing = geojson.coordinates[0];
      const geojsonResult = osmJsonToGeojson(data, aoiRing);
      if (geojsonResult.features.length > 0) {
        console.log(`[Overpass] Got ${geojsonResult.features.length} buildings from ${endpoint}`);
        return geojsonResult;
      }
    } catch (e) {
      console.warn(`[Overpass] ${endpoint} failed:`, e.message);
    }
  }
  return null;
}

/** Ray-casting point-in-polygon test (handles concave polygons). */
function pointInPolygon(px, py, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const xi = ring[i][0], yi = ring[i][1];
    const xj = ring[j][0], yj = ring[j][1];
    const intersect = yi > py !== yj > py && px < ((xj - xi) * (py - yi)) / (yj - yi) + xi;
    if (intersect) inside = !inside;
  }
  return inside;
}

/** Rough centroid of a polygon ring (average of vertices). */
function ringCentroid(ring) {
  let sx = 0, sy = 0, n = ring.length;
  ring.forEach(([x, y]) => { sx += x; sy += y; });
  return [sx / n, sy / n];
}


/** Parse Overpass JSON → GeoJSON FeatureCollection, clipped to aoiRing. */
function osmJsonToGeojson(data, aoiRing) {
  const elements = data.elements || [];
  const nodes = {};
  elements.forEach((el) => {
    if (el.type === 'node') nodes[el.id] = [el.lon, el.lat];
  });

  const features = [];
  elements.forEach((el) => {
    if (el.type !== 'way') return;
    const coords = (el.nodes || []).map((id) => nodes[id]).filter(Boolean);
    if (coords.length < 4) return;
    if (coords[0][0] !== coords[coords.length - 1][0]) coords.push(coords[0]);

    // ── Only include buildings whose centroid is inside the drawn polygon ──
    if (aoiRing) {
      const [cx, cy] = ringCentroid(coords);
      if (!pointInPolygon(cx, cy, aoiRing)) return;
    }

    features.push({
      type: 'Feature',
      geometry: { type: 'Polygon', coordinates: [coords] },
      properties: {
        osm_id: el.id,
        building: el.tags?.building || 'yes',
        name: el.tags?.name || '',
      },
    });
  });

  return { type: 'FeatureCollection', features };
}


// ─── Mock data ────────────────────────────────────────────────────────────────

export const MOCK_RESULT = {
  task_id: 'abc123',
  status: 'completed',
  total_buildings: 1247,
  total_area_km2: 3.42,
  avg_building_size_m2: 187,
  density_per_km2: 364,
  size_distribution: { small: 423, medium: 614, large: 210 },
  land_use: { residential: 820, commercial: 215, industrial: 98, unknown: 114 },
  density_zones: [
    { zone: 'NW', density: 312 }, { zone: 'NE', density: 489 },
    { zone: 'SW', density: 201 }, { zone: 'SE', density: 412 },
    { zone: 'Center', density: 598 },
  ],
  geojson: { type: 'FeatureCollection', features: [] },
};

function delay(ms) { return new Promise((r) => setTimeout(r, ms)); }

export function extractErrorMessage(err) {
  const data = err?.response?.data;
  if (!data) return err?.message || 'Unknown error';
  if (typeof data === 'string') return data;
  if (data.error) return data.error;
  if (data.detail) return data.detail;
  return Object.entries(data).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(', ') : v}`).join(' | ') || 'Request failed';
}

// ─── API calls ────────────────────────────────────────────────────────────────

/**
 * POST /api/analyze/
 * Fetches real buildings from Overpass (browser), then submits to Django.
 * Falls back to letting Django generate synthetic data if Overpass unavailable.
 */
export async function analyzeArea(geojson, regionName = '', onStatus) {
  if (!BASE_URL) {
    await delay(800);
    return { task_id: MOCK_RESULT.task_id, status: 'pending' };
  }

  // Step 1: fetch buildings from Overpass (browser network — no firewall)
  onStatus?.('fetching');
  let prefetchedBuildings = null;
  try {
    prefetchedBuildings = await fetchBuildingsFromOverpass(geojson);
  } catch (e) {
    console.warn('Overpass prefetch failed:', e);
  }

  // Step 2: submit to Django (with or without pre-fetched buildings)
  onStatus?.('pending');
  const payload = { geojson, region_name: regionName };
  if (prefetchedBuildings && prefetchedBuildings.features.length > 0) {
    payload.buildings_geojson = prefetchedBuildings;
  }

  const response = await axios.post(`${BASE_URL}/api/analyze/`, payload);
  return response.data;
}

/**
 * GET /api/results/<task_id>/
 * Polls until status is 'completed' or 'failed'.
 */
export async function pollResult(taskId, onStatusUpdate, opts = {}) {
  const { intervalMs = 2000, maxWaitMs = 5 * 60 * 1000 } = opts;
  if (!BASE_URL) {
    onStatusUpdate?.('processing');
    await delay(1500);
    return MOCK_RESULT;
  }

  const deadline = Date.now() + maxWaitMs;
  while (Date.now() < deadline) {
    const response = await axios.get(`${BASE_URL}/api/results/${taskId}/`);
    const data = response.data;
    onStatusUpdate?.(data.status);
    if (data.status === 'completed') return data;
    if (data.status === 'failed') throw new Error(data.error_message || 'Analysis failed on the server.');
    await delay(intervalMs);
  }
  throw new Error(`Analysis timed out after ${maxWaitMs / 1000}s.`);
}

export async function fetchHistory() {
  if (!BASE_URL) return { count: 0, results: [] };
  const response = await axios.get(`${BASE_URL}/api/history/`);
  return response.data;
}

/**
 * POST /api/similarity/
 * Submits the reference polygon and the target map bounding box to trigger 
 * the STAC API signature search.
 */
export async function analyzeSimilarity(referenceGeojson, searchBbox, onStatus) {
  if (!BASE_URL) {
    await delay(800);
    return { task_id: 'mock-sim', status: 'pending' };
  }

  onStatus?.('pending');
  const payload = { 
    reference_geojson: referenceGeojson, 
    search_bbox: searchBbox // [minLnt, minLat, maxLng, maxLat]
  };

  const response = await axios.post(`${BASE_URL}/api/similarity/`, payload);
  return response.data;
}

/**
 * GET /api/results/similarity/<task_id>/
 * Polls the celery queue for the generated similarity TIFF/base64 overlay.
 */
export async function pollSimilarityResult(taskId, onStatusUpdate, opts = {}) {
  const { intervalMs = 2500, maxWaitMs = 10 * 60 * 1000 } = opts; // Allow up to 10 mins for STAC downloads 
  if (!BASE_URL) {
    onStatusUpdate?.('processing');
    await delay(2000);
    return { status: 'completed', image_base64: null, bounds: null };
  }

  const deadline = Date.now() + maxWaitMs;
  while (Date.now() < deadline) {
    const response = await axios.get(`${BASE_URL}/api/results/similarity/${taskId}/`);
    const data = response.data;
    onStatusUpdate?.(data.status);
    if (data.status === 'completed') return data;
    if (data.status === 'failed') throw new Error(data.error_message || 'Similarity analysis failed on the server.');
    await delay(intervalMs);
  }
  throw new Error(`Similarity analysis timed out after ${maxWaitMs / 1000}s.`);
}
