import React from 'react';
import LocationSearch from './LocationSearch';

function MetricCard({ icon, label, value, unit, accent = false, delay = 0 }) {
  return (
    <div
      className="fade-in-up flex items-start gap-3 p-3.5 rounded-xl transition-all duration-200"
      style={{
        background: accent ? 'rgba(0,212,170,0.08)' : '#0f1117',
        border: `1px solid ${accent ? '#00d4aa40' : '#2a2d3a'}`,
        animationDelay: `${delay}ms`,
      }}
    >
      <span className="text-xl mt-0.5">{icon}</span>
      <div className="min-w-0">
        <p className="text-[11px] text-gray-500 uppercase tracking-wide font-medium truncate">
          {label}
        </p>
        <p
          className="text-xl font-bold leading-tight mt-0.5"
          style={{ color: accent ? '#00d4aa' : '#f1f5f9' }}
        >
          {value}
          {unit && (
            <span className="text-xs font-normal ml-1 text-gray-400">{unit}</span>
          )}
        </p>
      </div>
    </div>
  );
}

export default function Sidebar({
  regionName,
  onRegionNameChange,
  onActivateDraw,
  onRunAnalysis,
  hasPolygon,
  loading,
  taskStatus,
  analysisResult,
  drawActive,
  onLocationResult,
  onRunSimilarity,
  similarityLoading,
  similarityStatus,
}) {
  // Human-readable status label shown in the spinner button
  const statusLabel = {
    fetching: 'Fetching buildings…',
    pending: 'Submitting…',
    processing: 'Processing…',
    completed: 'Done',
    failed: 'Failed',
  }[taskStatus] || 'Analyzing…';

  const simStatusLabel = {
    pending: 'Submitting…',
    processing: 'Scanning STAC…',
    completed: 'Done',
    failed: 'Failed',
  }[similarityStatus] || 'Search Similar';

  return (
    <div
      className="flex flex-col h-full overflow-y-auto py-4"
      style={{
        background: '#1a1d27',
        borderRight: '1px solid #2a2d3a',
        width: '300px',
        flexShrink: 0,
      }}
    >
      {/* Brand header */}
      <div className="px-4 mb-5">
        <div className="flex items-center gap-2 mb-1">
          <div
            className="w-7 h-7 rounded-lg flex items-center justify-center text-sm font-bold"
            style={{ background: 'linear-gradient(135deg, #00d4aa, #00a887)' }}
          >
            🛰
          </div>
          <span className="font-bold text-white tracking-tight">SatAnalyze</span>
        </div>
        <p className="text-[11px] text-gray-500">Satellite Building Intelligence</p>
      </div>

      <div className="px-4 space-y-4 flex-1">
        {/* Location search */}
        <LocationSearch onResult={onLocationResult} />

        {/* Region name */}
        <div>
          <label className="block text-xs font-medium text-gray-400 mb-1.5 uppercase tracking-wide">
            Region Name
          </label>
          <input
            type="text"
            value={regionName}
            onChange={(e) => onRegionNameChange(e.target.value)}
            placeholder="e.g. Cairo Downtown"
            className="w-full px-3 py-2.5 rounded-xl text-sm text-white outline-none transition-all duration-200 placeholder-gray-600"
            style={{
              background: '#0f1117',
              border: '1px solid #2a2d3a',
            }}
            onFocus={(e) => {
              e.target.style.borderColor = '#00d4aa';
              e.target.style.boxShadow = '0 0 0 3px rgba(0,212,170,0.1)';
            }}
            onBlur={(e) => {
              e.target.style.borderColor = '#2a2d3a';
              e.target.style.boxShadow = 'none';
            }}
          />
        </div>

        {/* Draw Area button */}
        <div>
          <label className="block text-xs font-medium text-gray-400 mb-1.5 uppercase tracking-wide">
            Area of Interest
          </label>
          <button
            onClick={onActivateDraw}
            className="w-full py-2.5 rounded-xl text-sm font-medium transition-all duration-200 flex items-center justify-center gap-2"
            style={
              drawActive
                ? {
                    background: 'rgba(0,212,170,0.15)',
                    border: '1px solid #00d4aa',
                    color: '#00d4aa',
                  }
                : {
                    background: '#0f1117',
                    border: '1px solid #2a2d3a',
                    color: '#e2e8f0',
                  }
            }
          >
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6" />
              <line x1="8" y1="2" x2="8" y2="18" />
              <line x1="16" y1="6" x2="16" y2="22" />
            </svg>
            {drawActive ? 'Drawing…' : hasPolygon ? 'Redraw Area' : 'Draw Area'}
          </button>
        </div>

        {/* Status indicator */}
        {hasPolygon && !drawActive && (
          <div
            className="flex items-center gap-2 px-3 py-2 rounded-lg text-xs"
            style={{
              background: 'rgba(0,212,170,0.08)',
              border: '1px solid rgba(0,212,170,0.2)',
              color: '#00d4aa',
            }}
          >
            <span className="w-2 h-2 rounded-full bg-accent inline-block" style={{ background: '#00d4aa' }} />
            Polygon ready
          </div>
        )}

        {/* Run Analysis button */}
        <button
          onClick={onRunAnalysis}
          disabled={!hasPolygon || loading}
          className={`w-full py-3 rounded-xl text-sm font-semibold transition-all duration-200 flex items-center justify-center gap-2 ${
            hasPolygon && !loading ? 'pulse-accent' : ''
          }`}
          style={
            hasPolygon && !loading
              ? {
                  background: 'linear-gradient(135deg, #00d4aa, #00a887)',
                  color: '#0f1117',
                  cursor: 'pointer',
                }
              : {
                  background: '#2a2d3a',
                  color: '#4b5563',
                  cursor: 'not-allowed',
                }
          }
        >
          {loading ? (
            <>
              <svg
                className="spinner w-4 h-4"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.5"
              >
                <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
              </svg>
              {statusLabel}
            </>
          ) : (
            <>
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                <circle cx="11" cy="11" r="8" />
                <line x1="21" y1="21" x2="16.65" y2="16.65" />
              </svg>
              Run Analysis
            </>
          )}
        </button>

        {/* Global Search Similarity Button */}
        {hasPolygon && (
          <button
            onClick={onRunSimilarity}
            disabled={similarityLoading || loading}
            className={`w-full py-2.5 rounded-xl text-sm font-semibold transition-all duration-200 flex items-center justify-center gap-2 mt-2`}
            style={
              !similarityLoading && !loading
                ? {
                    background: 'transparent',
                    border: '1px solid #c084fc',
                    color: '#c084fc',
                    cursor: 'pointer',
                  }
                : {
                    background: 'transparent',
                    border: '1px solid #2a2d3a',
                    color: '#4b5563',
                    cursor: 'not-allowed',
                  }
            }
          >
            {similarityLoading ? (
              <>
                <svg
                  className="spinner w-4 h-4 text-purple-400"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2.5"
                >
                  <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
                </svg>
                <span className="text-purple-400">{simStatusLabel}</span>
              </>
            ) : (
              <>
                <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5">
                  <path d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
                </svg>
                Search Map for Signature
              </>
            )}
          </button>
        )}

        {/* Divider */}
        {analysisResult && (
          <div style={{ borderTop: '1px solid #2a2d3a', paddingTop: '16px' }}>
            <p className="text-xs font-semibold text-gray-400 uppercase tracking-widest mb-3">
              Analysis Results
            </p>

            <div className="space-y-2">
              <MetricCard
                icon="🏢"
                label="Total Buildings"
                value={analysisResult.total_buildings.toLocaleString()}
                accent
                delay={0}
              />
              <MetricCard
                icon="🗺️"
                label="Built-up Area"
                value={analysisResult.total_area_km2}
                unit="km²"
                delay={80}
              />
              <MetricCard
                icon="📐"
                label="Avg. Building Size"
                value={analysisResult.avg_building_size_m2}
                unit="m²"
                delay={160}
              />
              <MetricCard
                icon="⚡"
                label="Building Density"
                value={analysisResult.density_per_km2}
                unit="bldgs/km²"
                delay={240}
              />
            </div>
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="px-4 mt-4">
        <p className="text-[10px] text-gray-600 text-center">
          Powered by satellite imagery · {new Date().getFullYear()}
        </p>
      </div>
    </div>
  );
}
