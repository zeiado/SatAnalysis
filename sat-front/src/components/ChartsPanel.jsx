import React from 'react';
import {
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer,
  PieChart, Pie, Cell, Legend,
  AreaChart, Area, CartesianGrid,
} from 'recharts';

const COLORS = {
  residential: '#00d4aa',
  commercial: '#3b82f6',
  industrial: '#f59e0b',
  unknown: '#6b7280',
};

const ZONE_COLORS = ['#00d4aa', '#00a887', '#007d64', '#005240', '#00291f'];

function StatCard({ icon, label, value, unit, delay = 0 }) {
  return (
    <div
      className="fade-in-up flex items-center gap-3 p-3 rounded-xl"
      style={{
        background: '#0f1117',
        border: '1px solid #2a2d3a',
        animationDelay: `${delay}ms`,
      }}
    >
      <div
        className="w-9 h-9 rounded-lg flex items-center justify-center text-lg flex-shrink-0"
        style={{ background: 'rgba(0,212,170,0.12)', color: '#00d4aa' }}
      >
        {icon}
      </div>
      <div className="min-w-0">
        <p className="text-[11px] text-gray-500 uppercase tracking-wide font-medium truncate">
          {label}
        </p>
        <p className="text-base font-bold text-white leading-tight">
          {value}
          {unit && (
            <span className="text-xs text-gray-400 font-normal ml-1">{unit}</span>
          )}
        </p>
      </div>
    </div>
  );
}

function SectionTitle({ children }) {
  return (
    <h3 className="text-xs font-semibold text-gray-400 uppercase tracking-widest mb-3">
      {children}
    </h3>
  );
}

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div
      className="rounded-lg px-3 py-2 text-xs"
      style={{ background: '#1a1d27', border: '1px solid #2a2d3a', color: '#e2e8f0' }}
    >
      {label && <p className="text-gray-400 mb-1">{label}</p>}
      {payload.map((p) => (
        <p key={p.name} style={{ color: p.color || '#00d4aa' }}>
          {p.name === 'density' ? 'Density' : p.name}: <strong>{p.value}</strong>
        </p>
      ))}
    </div>
  );
};

export default function ChartsPanel({ analysisResult }) {
  if (!analysisResult) {
    return (
      <div
        className="flex flex-col items-center justify-center h-full gap-4 px-6 text-center"
        style={{ background: '#1a1d27', borderLeft: '1px solid #2a2d3a' }}
      >
        <div
          className="w-16 h-16 rounded-2xl flex items-center justify-center text-3xl"
          style={{ background: 'rgba(0,212,170,0.08)' }}
        >
          📊
        </div>
        <div>
          <p className="text-gray-300 font-medium mb-1">No analysis yet</p>
          <p className="text-gray-500 text-sm">
            Draw an area on the map and run analysis to see charts
          </p>
        </div>
      </div>
    );
  }

  const { size_distribution, land_use, density_zones, total_buildings, total_area_km2, avg_building_size_m2, density_per_km2 } = analysisResult;

  const sizeData = [
    { name: 'Small', count: size_distribution.small },
    { name: 'Medium', count: size_distribution.medium },
    { name: 'Large', count: size_distribution.large },
  ];

  const landUseData = Object.entries(land_use).map(([key, value]) => ({
    name: key.charAt(0).toUpperCase() + key.slice(1),
    value,
    color: COLORS[key] || '#6b7280',
  }));

  const zoneData = (density_zones || []).map((z) => ({
    zone: z.zone,
    density: z.density,
  }));

  return (
    <div
      className="flex flex-col h-full overflow-y-auto"
      style={{ background: '#1a1d27', borderLeft: '1px solid #2a2d3a' }}
    >
      {/* Header */}
      <div
        className="px-4 pt-4 pb-3 sticky top-0 z-10"
        style={{ background: '#1a1d27', borderBottom: '1px solid #2a2d3a' }}
      >
        <h2 className="font-semibold text-white text-sm">Analytics Dashboard</h2>
        <p className="text-[11px] text-gray-500 mt-0.5">Building analysis insights</p>
      </div>

      <div className="p-4 space-y-6 flex-1">
        {/* Key metrics */}
        <div>
          <SectionTitle>Key Metrics</SectionTitle>
          <div className="grid grid-cols-2 gap-2">
            <StatCard icon="🏢" label="Buildings" value={total_buildings.toLocaleString()} delay={0} />
            <StatCard icon="📐" label="Built-up Area" value={total_area_km2} unit="km²" delay={50} />
            <StatCard icon="📏" label="Avg Size" value={avg_building_size_m2} unit="m²" delay={100} />
            <StatCard icon="⚡" label="Density" value={density_per_km2} unit="/km²" delay={150} />
          </div>
        </div>

        {/* Size distribution bar chart */}
        <div className="fade-in-up" style={{ animationDelay: '200ms' }}>
          <SectionTitle>Size Distribution</SectionTitle>
          <div
            className="rounded-xl p-3"
            style={{ background: '#0f1117', border: '1px solid #2a2d3a' }}
          >
            <ResponsiveContainer width="100%" height={150}>
              <BarChart data={sizeData} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
                <XAxis
                  dataKey="name"
                  tick={{ fill: '#9ca3af', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fill: '#9ca3af', fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip content={<CustomTooltip />} cursor={{ fill: 'rgba(255,255,255,0.04)' }} />
                <Bar dataKey="count" name="Buildings" radius={[4, 4, 0, 0]}>
                  {sizeData.map((_, i) => (
                    <Cell
                      key={i}
                      fill={i === 0 ? '#00d4aa' : i === 1 ? '#3b82f6' : '#f59e0b'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Land use pie chart */}
        <div className="fade-in-up" style={{ animationDelay: '300ms' }}>
          <SectionTitle>Land Use Breakdown</SectionTitle>
          <div
            className="rounded-xl p-3"
            style={{ background: '#0f1117', border: '1px solid #2a2d3a' }}
          >
            <ResponsiveContainer width="100%" height={180}>
              <PieChart>
                <Pie
                  data={landUseData}
                  cx="50%"
                  cy="45%"
                  innerRadius={45}
                  outerRadius={70}
                  paddingAngle={3}
                  dataKey="value"
                >
                  {landUseData.map((entry, index) => (
                    <Cell key={index} fill={entry.color} stroke="none" />
                  ))}
                </Pie>
                <Tooltip content={<CustomTooltip />} />
                <Legend
                  iconType="circle"
                  iconSize={8}
                  wrapperStyle={{ fontSize: '11px', color: '#9ca3af', paddingTop: '4px' }}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Density by zone area chart */}
        <div className="fade-in-up" style={{ animationDelay: '400ms' }}>
          <SectionTitle>Density by Zone</SectionTitle>
          <div
            className="rounded-xl p-3"
            style={{ background: '#0f1117', border: '1px solid #2a2d3a' }}
          >
            <ResponsiveContainer width="100%" height={140}>
              <AreaChart data={zoneData} margin={{ top: 4, right: 4, left: -20, bottom: 0 }}>
                <defs>
                  <linearGradient id="densityGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#00d4aa" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#00d4aa" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#2a2d3a" />
                <XAxis
                  dataKey="zone"
                  tick={{ fill: '#9ca3af', fontSize: 11 }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fill: '#9ca3af', fontSize: 10 }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip content={<CustomTooltip />} />
                <Area
                  type="monotone"
                  dataKey="density"
                  name="density"
                  stroke="#00d4aa"
                  strokeWidth={2}
                  fill="url(#densityGrad)"
                  dot={{ fill: '#00d4aa', r: 3, strokeWidth: 0 }}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
