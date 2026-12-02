import React, { useCallback, useEffect, useState } from 'react';
import { Download } from 'lucide-react';
import { PlotlyChart } from '../components/PlotlyChart';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export const AnalyticsReportsPage: React.FC = () => {
  const [summary, setSummary] = useState<any | null>(null);
  const [zones, setZones] = useState<any[]>([]);
  const [days, setDays] = useState(7);
  const [zoneId, setZoneId] = useState('');

  const load = useCallback(async () => {
    const q = new URLSearchParams({ days: String(days) });
    if (zoneId) q.set('zone_id', zoneId);
    const [s, z] = await Promise.all([
      api.get<any>(`/analytics/summary?${q.toString()}`),
      api.get<any[]>('/geography/zones'),
    ]);
    setSummary(s);
    setZones(z);
  }, [days, zoneId]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  if (!summary) return <div className="neer-card p-6 text-sm text-[#5B6F84]">Loading operational water analytics...</div>;

  const kpis = summary.operational_kpis;
  const streets: any[] = summary.street_consumption || [];
  const hydraulics: any[] = summary.pipeline_hydraulics || [];
  const activeHydraulics = hydraulics.filter((h) => h.flow_lpm !== null || h.pressure_bar !== null);

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-[#0F2942]">Water Consumption, Street Averages &amp; Flow Speed Analytics</h1>
          <p className="text-xs text-[#5B6F84]">
            Measured consumption by street, daily supply trends, pipeline water velocity (m/s), and line pressure (bar).
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select value={days} onChange={(e) => setDays(Number(e.target.value))} className="neer-input w-32 text-xs">
            <option value={7}>Last 7 Days</option>
            <option value={14}>Last 14 Days</option>
            <option value={30}>Last 30 Days</option>
          </select>
          <select value={zoneId} onChange={(e) => setZoneId(e.target.value)} className="neer-input w-44 text-xs">
            <option value="">All Zones</option>
            {zones.map((z) => <option key={z.id} value={z.id}>{z.name}</option>)}
          </select>
          <button
            type="button"
            onClick={() => api.downloadBlob(`/analytics/export/csv?days=${days}${zoneId ? `&zone_id=${zoneId}` : ''}`, 'neertrix_report.csv')}
            className="neer-btn-secondary text-xs"
          >
            <Download className="w-3.5 h-3.5" /> Export CSV
          </button>
          <button
            type="button"
            onClick={() => api.downloadBlob(`/analytics/export/pdf?days=${days}${zoneId ? `&zone_id=${zoneId}` : ''}`, 'neertrix_report.pdf')}
            className="neer-btn-primary text-xs"
          >
            <Download className="w-3.5 h-3.5" /> Export PDF
          </button>
        </div>
      </div>

      {/* Key Operational Metrics */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="neer-card p-3.5">
          <div className="text-xs text-[#5B6F84]">Total Water Consumed ({days}d)</div>
          <div className="text-lg font-bold text-[#0F2942] mt-0.5">
            {((kpis.total_consumed_liters || 0) / 1000).toFixed(2)} KL
          </div>
          <div className="text-[11px] text-[#5B6F84]">{(kpis.total_consumed_liters || 0).toLocaleString('en-IN')} L metered</div>
        </div>
        <div className="neer-card p-3.5">
          <div className="text-xs text-[#5B6F84]">Avg Water Used per Street</div>
          <div className="text-lg font-bold text-[#0F2942] mt-0.5">
            {(kpis.avg_water_per_street_liters || 0).toLocaleString('en-IN')} L
          </div>
          <div className="text-[11px] text-[#5B6F84]">Across {streets.length} metered street(s)</div>
        </div>
        <div className="neer-card p-3.5">
          <div className="text-xs text-[#5B6F84]">Avg Water Speed (Velocity)</div>
          <div className="text-lg font-bold text-[#0F2942] mt-0.5">
            {kpis.avg_water_speed_mps !== null ? `${kpis.avg_water_speed_mps} m/s` : 'Unavailable'}
          </div>
          <div className="text-[11px] text-[#5B6F84]">Calculated from flow &amp; pipe bore</div>
        </div>
        <div className="neer-card p-3.5">
          <div className="text-xs text-[#5B6F84]">Avg Network Pressure</div>
          <div className="text-lg font-bold text-[#0F2942] mt-0.5">
            {kpis.avg_network_pressure_bar !== null ? `${kpis.avg_network_pressure_bar} bar` : 'Unavailable'}
          </div>
          <div className="text-[11px] text-[#5B6F84]">{kpis.sensors_online} / {kpis.sensors_total} sensors online</div>
        </div>
      </div>

      {/* Charts Row 1: Street Water Consumption + Daily Consumption */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="neer-card p-4">
          <h2 className="text-sm font-bold text-[#0F2942] mb-2">Water Used by Street (Total vs Daily Avg Liters)</h2>
          {streets.length === 0 ? (
            <p className="text-xs text-[#5B6F84] py-8 text-center">No street-level meter readings recorded.</p>
          ) : (
            <PlotlyChart
              data={[
                {
                  x: streets.map((s) => s.street_name),
                  y: streets.map((s) => s.total_liters),
                  name: `Total (${days}d) L`,
                  type: 'bar',
                  marker: { color: '#1E4D7B' },
                },
                {
                  x: streets.map((s) => s.street_name),
                  y: streets.map((s) => s.avg_daily_liters),
                  name: 'Avg Daily L',
                  type: 'bar',
                  marker: { color: '#0F8A9C' },
                },
              ]}
              layout={{ barmode: 'group', yaxis: { title: 'Liters (L)' }, xaxis: { tickangle: -20 } }}
            />
          )}
        </div>

        <div className="neer-card p-4">
          <h2 className="text-sm font-bold text-[#0F2942] mb-2">Daily Network Water Consumption (KL)</h2>
          {!summary.charts.household_consumption_daily.x.length ? (
            <p className="text-xs text-[#5B6F84] py-8 text-center">No daily consumption data available.</p>
          ) : (
            <PlotlyChart
              data={[
                {
                  x: summary.charts.household_consumption_daily.x,
                  y: summary.charts.household_consumption_daily.y_kl,
                  type: 'bar',
                  name: 'Daily Usage (KL)',
                  marker: { color: '#0F8A9C' },
                },
              ]}
              layout={{ yaxis: { title: 'Kiloliters (KL)' } }}
            />
          )}
        </div>
      </div>

      {/* Charts Row 2: Pipeline Water Speed (m/s) vs Pressure (bar) + Hourly Pressure/Flow */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="neer-card p-4">
          <h2 className="text-sm font-bold text-[#0F2942] mb-2">Water Speed (m/s) &amp; Pressure (bar) by Pipeline</h2>
          {activeHydraulics.length === 0 ? (
            <p className="text-xs text-[#5B6F84] py-8 text-center">No active pipeline speed or pressure sensors available.</p>
          ) : (
            <PlotlyChart
              data={[
                {
                  x: activeHydraulics.map((h) => h.segment_code),
                  y: activeHydraulics.map((h) => h.pressure_bar),
                  name: 'Pressure (bar)',
                  type: 'bar',
                  marker: { color: '#1E4D7B' },
                },
                {
                  x: activeHydraulics.map((h) => h.segment_code),
                  y: activeHydraulics.map((h) => h.water_speed_mps),
                  name: 'Water Speed (m/s)',
                  yaxis: 'y2',
                  type: 'scatter',
                  mode: 'lines+markers',
                  line: { color: '#D97706', width: 2.5 },
                },
              ]}
              layout={{
                yaxis: { title: 'Pressure (bar)' },
                yaxis2: { title: 'Speed (m/s)', overlaying: 'y', side: 'right' },
              }}
            />
          )}
        </div>

        <div className="neer-card p-4">
          <h2 className="text-sm font-bold text-[#0F2942] mb-2">Hourly Network Pressure &amp; Flow Profile</h2>
          {!summary.charts.pressure_history.x.length && !summary.charts.flow_history.x.length ? (
            <p className="text-xs text-[#5B6F84] py-8 text-center">No hourly telemetry recorded.</p>
          ) : (
            <PlotlyChart
              data={[
                { x: summary.charts.pressure_history.x, y: summary.charts.pressure_history.y, name: 'Avg Pressure (bar)', type: 'scatter', line: { color: '#1E4D7B' } },
                { x: summary.charts.flow_history.x, y: summary.charts.flow_history.y, name: 'Avg Flow (L/min)', yaxis: 'y2', type: 'scatter', line: { color: '#0F8A9C' } },
              ]}
              layout={{
                yaxis: { title: 'Pressure (bar)' },
                yaxis2: { title: 'Flow (L/min)', overlaying: 'y', side: 'right' },
              }}
            />
          )}
        </div>
      </div>

      {/* Detailed Street Consumption & Pipeline Hydraulics Tables */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="neer-card p-4 overflow-x-auto">
          <h2 className="text-sm font-bold text-[#0F2942] mb-2">Street-Level Water Consumption Summary</h2>
          <table className="w-full text-xs">
            <thead className="border-b border-[#DCE4EE] text-[#5B6F84]">
              <tr>
                <th className="text-left py-2">Street</th>
                <th className="text-left py-2">Zone</th>
                <th className="text-left py-2">Total (L)</th>
                <th className="text-left py-2">Avg/Day (L)</th>
                <th className="text-left py-2">Avg/Meter (L)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDF2F7]">
              {streets.map((s, idx) => (
                <tr key={idx}>
                  <td className="py-2 font-semibold">{s.street_name}</td>
                  <td className="py-2 text-[#5B6F84]">{s.zone_name}</td>
                  <td className="py-2">{s.total_liters.toLocaleString('en-IN')}</td>
                  <td className="py-2">{s.avg_daily_liters.toLocaleString('en-IN')}</td>
                  <td className="py-2">{s.avg_per_meter_liters.toLocaleString('en-IN')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="neer-card p-4 overflow-x-auto">
          <h2 className="text-sm font-bold text-[#0F2942] mb-2">Pipeline Pressure &amp; Water Speed Table</h2>
          <table className="w-full text-xs">
            <thead className="border-b border-[#DCE4EE] text-[#5B6F84]">
              <tr>
                <th className="text-left py-2">Segment</th>
                <th className="text-left py-2">Role</th>
                <th className="text-left py-2">Flow (L/m)</th>
                <th className="text-left py-2">Speed (m/s)</th>
                <th className="text-left py-2">Pressure</th>
                <th className="text-left py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDF2F7]">
              {hydraulics.map((h, idx) => (
                <tr key={idx}>
                  <td className="py-2 font-semibold">{h.segment_code}</td>
                  <td className="py-2 capitalize">{h.pipeline_role}</td>
                  <td className="py-2">{h.flow_lpm ?? '—'}</td>
                  <td className="py-2">{h.water_speed_mps ?? '—'}</td>
                  <td className="py-2">{h.pressure_bar !== null ? `${h.pressure_bar} bar` : '—'}</td>
                  <td className="py-2"><StatusBadge status={h.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
