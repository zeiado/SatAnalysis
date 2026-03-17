import React, { useState, useRef, useCallback, useEffect } from 'react';
import Map, { Source, Layer, NavigationControl } from 'react-map-gl/maplibre';
import MapboxDraw from '@mapbox/mapbox-gl-draw';
import 'maplibre-gl/dist/maplibre-gl.css';
import '@mapbox/mapbox-gl-draw/dist/mapbox-gl-draw.css';

// ── Tile sources ─────────────────────────────────────────────────────────────

// Esri World Imagery — free, no API key, real satellite
const ESRI_SATELLITE_STYLE = {
  version: 8,
  glyphs: 'https://fonts.openmaptiles.org/{fontstack}/{range}.pbf',
  sources: {
    esri: {
      type: 'raster',
      tiles: [
        'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
      ],
      tileSize: 256,
      maxzoom: 19,
      attribution:
        'Tiles © Esri, Source: Esri, DigitalGlobe, GeoEye, Earthstar Geographics, CNES/Airbus DS, USDA, USGS, AeroGRID, IGN',
    },
    'esri-labels': {
      type: 'raster',
      tiles: [
        'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
      ],
      tileSize: 256,
      maxzoom: 19,
    },
  },
  layers: [
    { id: 'esri-satellite', type: 'raster', source: 'esri' },
    { id: 'esri-labels', type: 'raster', source: 'esri-labels' },
  ],
};

// ── Building layer styles ─────────────────────────────────────────────────────

const buildingFillStyle = {
  id: 'buildings-fill',
  type: 'fill',
  paint: {
    'fill-color': [
      'match', ['get', 'category'],
      'high',   '#ef4444',
      'medium', '#eab308',
      'low',    '#22c55e',
      '#00d4aa',
    ],
    'fill-opacity': 0.55,
  },
};

const buildingOutlineStyle = {
  id: 'buildings-outline',
  type: 'line',
  paint: { 'line-color': '#ffffff', 'line-width': 0.6, 'line-opacity': 0.4 },
};

// ── Draw plugin styles (teal accent) ─────────────────────────────────────────

const DRAW_STYLES = [
  {
    id: 'gl-draw-polygon-fill',
    type: 'fill',
    filter: ['all', ['==', '$type', 'Polygon'], ['!=', 'mode', 'static']],
    paint: { 'fill-color': '#00d4aa', 'fill-opacity': 0.15 },
  },
  {
    id: 'gl-draw-polygon-stroke',
    type: 'line',
    filter: ['all', ['==', '$type', 'Polygon'], ['!=', 'mode', 'static']],
    paint: { 'line-color': '#00d4aa', 'line-width': 2.5 },
  },
  {
    id: 'gl-draw-vertex',
    type: 'circle',
    filter: ['all', ['==', '$type', 'Point'], ['==', 'meta', 'vertex']],
    paint: { 'circle-radius': 5, 'circle-color': '#00d4aa', 'circle-stroke-color': '#fff', 'circle-stroke-width': 1 },
  },
  {
    id: 'gl-draw-midpoint',
    type: 'circle',
    filter: ['all', ['==', '$type', 'Point'], ['==', 'meta', 'midpoint']],
    paint: { 'circle-radius': 3, 'circle-color': '#00d4aa' },
  },
];

// ─────────────────────────────────────────────────────────────────────────────

export default function MapPanel({ onPolygonDrawn, drawActive, analysisResult, similarityResult, flyToLocation, onBoundsChange }) {
  const mapRef = useRef(null);
  const drawRef = useRef(null);

  const [viewState, setViewState] = useState({
    longitude: 31.2357,
    latitude: 30.0444,
    zoom: 11,
    pitch: 0,
    bearing: 0,
  });

  const buildingGeoJSON = analysisResult?.geojson || null;

  // ── Initialise MapboxDraw on map load ──────────────────────────────────────
  const onMapLoad = useCallback(() => {
    const map = mapRef.current?.getMap();
    if (!map || drawRef.current) return;

    const draw = new MapboxDraw({
      displayControlsDefault: false,
      controls: { polygon: true, trash: true },
      defaultMode: 'simple_select',
      styles: DRAW_STYLES,
    });

    map.addControl(draw, 'top-left');
    drawRef.current = draw;

    map.on('draw.create', (e) => {
      if (e.features.length > 0) onPolygonDrawn(e.features[0].geometry);
    });
    map.on('draw.update', (e) => {
      if (e.features.length > 0) onPolygonDrawn(e.features[0].geometry);
    });
    map.on('draw.delete', () => onPolygonDrawn(null));
  }, [onPolygonDrawn]);

  // ── Activate draw mode when sidebar button is clicked ─────────────────────
  useEffect(() => {
    if (drawActive && drawRef.current) {
      drawRef.current.deleteAll();
      drawRef.current.changeMode('draw_polygon');
    }
  }, [drawActive]);

  // ── Fly to a searched location ─────────────────────────────────────────────
  useEffect(() => {
    if (!flyToLocation) return;
    const map = mapRef.current?.getMap();
    if (map) {
      map.flyTo({
        center: [flyToLocation.lon, flyToLocation.lat],
        zoom: flyToLocation.zoom || 13,
        duration: 1800,
        essential: true,
      });
    } else {
      // Fallback: update viewState
      setViewState((v) => ({
        ...v,
        longitude: flyToLocation.lon,
        latitude: flyToLocation.lat,
        zoom: flyToLocation.zoom || 13,
      }));
    }
  }, [flyToLocation]);

  const handleMoveEnd = useCallback((evt) => {
    setViewState(evt.viewState);
    if (onBoundsChange && mapRef.current) {
      const bounds = mapRef.current.getMap().getBounds();
      // Format: [min_lon, min_lat, max_lon, max_lat]
      onBoundsChange([bounds.getWest(), bounds.getSouth(), bounds.getEast(), bounds.getNorth()]);
    }
  }, [onBoundsChange]);

  return (
    <div className="map-container relative">
      <Map
        ref={mapRef}
        {...viewState}
        onMove={handleMoveEnd}
        style={{ width: '100%', height: '100%' }}
        mapStyle={ESRI_SATELLITE_STYLE}
        onLoad={onMapLoad}
      >
        <NavigationControl position="bottom-right" />

        {buildingGeoJSON && buildingGeoJSON.features?.length > 0 && (
          <Source id="buildings" type="geojson" data={buildingGeoJSON}>
            <Layer {...buildingFillStyle} />
            <Layer {...buildingOutlineStyle} />
          </Source>
        )}

        {similarityResult?.image_base64 && similarityResult?.bounds && (
          <Source 
            id="similarity-overlay" 
            type="image" 
            url={similarityResult.image_base64}
            coordinates={[
              [similarityResult.bounds[0][1], similarityResult.bounds[1][0]], // Top left: [lon, lat]
              [similarityResult.bounds[1][1], similarityResult.bounds[1][0]], // Top right: [lon, lat]
              [similarityResult.bounds[1][1], similarityResult.bounds[0][0]], // Bottom right: [lon, lat]
              [similarityResult.bounds[0][1], similarityResult.bounds[0][0]]  // Bottom left: [lon, lat]
            ]}
          >
            <Layer 
              id="similarity-layer" 
              type="raster" 
              paint={{ 'raster-opacity': 0.85 }} 
            />
          </Source>
        )}
      </Map>

      {/* Legend — shown after analysis */}
      {analysisResult && (
        <div
          className="absolute bottom-8 left-4 rounded-xl p-3 text-xs space-y-1.5"
          style={{ background: 'rgba(15,17,23,0.88)', border: '1px solid #2a2d3a', backdropFilter: 'blur(6px)' }}
        >
          <p className="text-gray-400 font-medium mb-2 uppercase tracking-wider text-[10px]">
            Building Density
          </p>
          {[
            { color: '#22c55e', label: 'Low  (<200/km²)' },
            { color: '#eab308', label: 'Medium (200–500/km²)' },
            { color: '#ef4444', label: 'High  (>500/km²)' },
          ].map(({ color, label }) => (
            <div key={label} className="flex items-center gap-2">
              <span className="w-3 h-3 rounded-sm flex-shrink-0" style={{ background: color }} />
              <span className="text-gray-300">{label}</span>
            </div>
          ))}
        </div>
      )}

      {/* Draw hint */}
      {drawActive && (
        <div
          className="absolute top-4 left-1/2 -translate-x-1/2 px-4 py-2 rounded-full text-sm font-medium pointer-events-none"
          style={{
            background: 'rgba(0,212,170,0.15)',
            border: '1px solid #00d4aa',
            color: '#00d4aa',
            backdropFilter: 'blur(6px)',
          }}
        >
          Click to place points · double-click to finish
        </div>
      )}
    </div>
  );
}
