import React, { useState, useRef, useCallback } from 'react';

/**
 * LocationSearch — calls Nominatim (OpenStreetMap geocoder, free, no API key)
 * to convert an address/place name into lat/lon, then calls onResult
 * which causes the map to fly to that location.
 */
export default function LocationSearch({ onResult }) {
  const [query, setQuery] = useState('');
  const [suggestions, setSuggestions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [focused, setFocused] = useState(false);
  const debounceRef = useRef(null);

  const search = useCallback(async (q) => {
    if (!q.trim() || q.trim().length < 3) {
      setSuggestions([]);
      return;
    }
    setLoading(true);
    try {
      const url = `https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(q)}&limit=5&addressdetails=1`;
      const res = await fetch(url, {
        headers: { 'Accept-Language': 'en', 'User-Agent': 'SatAnalyze/1.0' },
      });
      const data = await res.json();
      setSuggestions(data);
    } catch {
      setSuggestions([]);
    } finally {
      setLoading(false);
    }
  }, []);

  const handleChange = (e) => {
    const val = e.target.value;
    setQuery(val);
    clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => search(val), 400);
  };

  const handleSelect = (place) => {
    setQuery(place.display_name.split(',').slice(0, 2).join(','));
    setSuggestions([]);

    // Compute a good zoom from the bounding box size
    const bb = place.boundingbox; // [south, north, west, east]
    let zoom = 13;
    if (bb) {
      const latSpan = parseFloat(bb[1]) - parseFloat(bb[0]);
      if (latSpan > 5) zoom = 7;
      else if (latSpan > 1) zoom = 10;
      else if (latSpan > 0.1) zoom = 12;
      else zoom = 14;
    }

    onResult({
      lat: parseFloat(place.lat),
      lon: parseFloat(place.lon),
      zoom,
      displayName: place.display_name,
    });
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Escape') {
      setSuggestions([]);
      setQuery('');
    }
    if (e.key === 'Enter' && suggestions.length > 0) {
      handleSelect(suggestions[0]);
    }
  };

  return (
    <div className="relative">
      <label className="block text-xs font-medium text-gray-400 mb-1.5 uppercase tracking-wide">
        Search Location
      </label>

      <div className="relative">
        {/* Search icon */}
        <svg
          className="absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-500 pointer-events-none"
          viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"
        >
          <circle cx="11" cy="11" r="8" />
          <line x1="21" y1="21" x2="16.65" y2="16.65" />
        </svg>

        <input
          type="text"
          value={query}
          onChange={handleChange}
          onKeyDown={handleKeyDown}
          onFocus={() => setFocused(true)}
          onBlur={() => setTimeout(() => setFocused(false), 200)}
          placeholder="City, address, region…"
          className="w-full pl-8 pr-8 py-2.5 rounded-xl text-sm text-white outline-none transition-all duration-200 placeholder-gray-600"
          style={{
            background: '#0f1117',
            border: `1px solid ${focused ? '#00d4aa' : '#2a2d3a'}`,
            boxShadow: focused ? '0 0 0 3px rgba(0,212,170,0.1)' : 'none',
          }}
        />

        {/* Spinner / clear */}
        {loading ? (
          <svg
            className="spinner absolute right-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-gray-500"
            viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"
          >
            <path d="M12 2v4M12 18v4M4.93 4.93l2.83 2.83M16.24 16.24l2.83 2.83M2 12h4M18 12h4M4.93 19.07l2.83-2.83M16.24 7.76l2.83-2.83" />
          </svg>
        ) : query ? (
          <button
            className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-500 hover:text-gray-300 transition-colors"
            onClick={() => { setQuery(''); setSuggestions([]); }}
            tabIndex={-1}
          >
            ✕
          </button>
        ) : null}
      </div>

      {/* Dropdown */}
      {suggestions.length > 0 && focused && (
        <div
          className="absolute z-50 w-full mt-1 rounded-xl overflow-hidden shadow-xl"
          style={{ background: '#1a1d27', border: '1px solid #2a2d3a' }}
        >
          {suggestions.map((place) => (
            <button
              key={place.place_id}
              onMouseDown={() => handleSelect(place)}
              className="w-full text-left px-3 py-2.5 text-xs hover:bg-white/5 transition-colors flex items-start gap-2 border-b last:border-b-0"
              style={{ borderColor: '#2a2d3a' }}
            >
              <svg className="w-3 h-3 flex-shrink-0 mt-0.5 text-gray-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M21 10c0 7-9 13-9 13s-9-6-9-13a9 9 0 0 1 18 0z" />
                <circle cx="12" cy="10" r="3" />
              </svg>
              <span className="text-gray-300 leading-snug line-clamp-2">
                {place.display_name}
              </span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
