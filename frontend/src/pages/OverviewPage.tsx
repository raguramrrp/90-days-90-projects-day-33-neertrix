import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  BarChart2,
  CalendarClock,
  Cylinder,
  Gauge,
  MapPin,
  RefreshCw,
  Waves,
} from 'lucide-react';
import { AssetControlPanel } from '../components/AssetControlPanel';
import { KpiCard } from '../components/KpiCard';
import { NetworkMapCanvas, SelectedMapAsset } from '../components/NetworkMapCanvas';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { OverviewResponse } from '../types';

export const OverviewPage: React.FC = () => {
  const [data, setData] = useState<OverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedAsset, setSelectedAsset] = useState<SelectedMapAsset | null>(null);

  const fetchOverview = useCallback(async () => {
    try {
      setError(null);
      const res = await api.get<OverviewResponse>('/overview');
      setData(res);
      setSelectedAsset((prev) => {
        if (prev) {
          const match = res.map_data.valves.find((v) => v.id === prev.asset?.id);
          if (prev.kind === 'valve' && match) return { kind: 'valve', asset: match };
        }
        const preferred = res.map_data.valves.find((v) => v.code === 'V-04') || res.map_data.valves[0];
        return preferred ? { kind: 'valve', asset: preferred } : null;
      });
    } catch (err: any) {
      setError(err.message || 'Unable to load operational overview.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchOverview();
  }, [fetchOverview]);

  if (loading) {
    return <div className="neer-card p-8 text-sm text-[#5B6F84]">Loading Water Distribution Control overview...</div>;
  }

  if (error || !data) {
    return (
      <StateBanner
        variant="error"
        title="Overview Unavailable"
        description={error || 'Unable to fetch network overview.'}
        action={
          <button type="button" onClick={fetchOverview} className="neer-btn-secondary text-xs">
            Retry
          </button>
        }
      />
    );
  }

  const m = data.metrics;
  const dailyBars: { day: string; kl: number }[] = (data.panels.consumption_summary as any).daily_bars || [];
  const maxBarKl = Math.max(1, ...dailyBars.map((b) => b.kl));

  return (
    <div className="space-y-4">
      {/* Page Title & Breadcrumb */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-[#0F2942] tracking-tight">
            Water Distribution Control
          </h1>
          <p className="text-xs text-[#5B6F84]">
            {data.locality?.breadcrumb || 'Tirunelveli Corporation / Palayamkottai / Shanthi Nagar'}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button type="button" onClick={fetchOverview} className="neer-btn-secondary text-xs">
            <RefreshCw className="w-3.5 h-3.5" /> Refresh Telemetry
          </button>
          <Link to="/admin/network" className="neer-btn-primary text-xs">
            Network Setup
          </Link>
        </div>
      </div>

      {/* Top 5 Primary KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <KpiCard
          icon={<Cylinder className="w-5 h-5" />}
          label="Tank Capacity"
          value={m.current_tank_level_pct !== null ? `${m.current_tank_level_pct}%` : 'Unavailable'}
          sublabel={
            m.registered_tanks > 0
              ? `${m.registered_tanks} tanks · ${(m.tank_storage_capacity_liters / 1000).toFixed(0)} KL max`
              : 'No tanks registered'
          }
          progressPct={m.current_tank_level_pct}
        />
        <KpiCard
          icon={<Waves className="w-5 h-5" />}
          label="Inlet Flow"
          value={m.incoming_water_flow_lpm !== null ? `${m.incoming_water_flow_lpm} L/min` : 'Unavailable'}
          sublabel={`${m.connected_sensors} / ${m.total_sensors} sensors online`}
        />
        <KpiCard
          icon={<Gauge className="w-5 h-5" />}
          label="Network Pressure"
          value={m.network_pressure_bar !== null ? `${m.network_pressure_bar} bar` : 'Unavailable'}
          sublabel={m.network_pressure_bar !== null ? 'Live sensor average' : 'No pressure telemetry'}
        />
        <KpiCard
          icon={<MapPin className="w-5 h-5" />}
          label="Active Zones"
          value={`${m.active_zones} / ${m.total_zones}`}
          sublabel={`${m.operational_motorised_valves} / ${m.total_motorised_valves} valves online`}
        />
        <KpiCard
          icon={<AlertTriangle className="w-5 h-5 text-[#D97706]" />}
          label="Open Complaints"
          value={String(m.open_complaints)}
          sublabel={data.system_connection_status === 'connected' ? 'Field controllers online' : 'Gateway disconnected'}
        />
      </div>

      {/* Main Centerpiece Map + Right Contextual Control Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-stretch">
        <div className="lg:col-span-8 xl:col-span-9">
          <NetworkMapCanvas
            centerLat={data.locality?.center_lat}
            centerLng={data.locality?.center_lng}
            zoom={data.locality?.default_zoom}
            mapData={data.map_data}
            selectedAsset={selectedAsset}
            onSelectAsset={setSelectedAsset}
          />
        </div>
        <div className="lg:col-span-4 xl:col-span-3">
          <AssetControlPanel selected={selectedAsset} onActionCompleted={fetchOverview} />
        </div>
      </div>

      {/* Bottom 3 Operational Panels */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="neer-card p-4 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-bold text-[#0F2942] flex items-center gap-2">
                <CalendarClock className="w-4 h-4 text-[#1E4D7B]" /> Water Distribution Schedule
              </h2>
              <Link to="/schedules" className="text-xs font-semibold text-[#1E4D7B] hover:underline">
                View Full Schedule →
              </Link>
            </div>
            {data.panels.upcoming_schedules.length === 0 ? (
              <p className="text-xs text-[#5B6F84] py-6 text-center">No distribution schedules configured yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-[#5B6F84] border-b border-[#EDF2F7]">
                      <th className="py-1.5 font-medium">Day</th>
                      <th className="py-1.5 font-medium">Area</th>
                      <th className="py-1.5 font-medium">Time</th>
                      <th className="py-1.5 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EDF2F7]">
                    {data.panels.upcoming_schedules.map((s: any, idx: number) => (
                      <tr key={idx}>
                        <td className="py-2 font-medium">{s.day_label}</td>
                        <td className="py-2">{s.zone_name}</td>
                        <td className="py-2 whitespace-nowrap">
                          {s.start_time}–{s.end_time}
                        </td>
                        <td className="py-2">
                          <StatusBadge status={s.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        <div className="neer-card p-4 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-bold text-[#0F2942] flex items-center gap-2">
                <AlertTriangle className="w-4 h-4 text-[#D97706]" /> Recent Complaints
              </h2>
              <Link to="/complaints" className="text-xs font-semibold text-[#1E4D7B] hover:underline">
                View All →
              </Link>
            </div>
            {data.panels.recent_complaints.length === 0 ? (
              <p className="text-xs text-[#5B6F84] py-6 text-center">No open complaints recorded.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-left text-[#5B6F84] border-b border-[#EDF2F7]">
                      <th className="py-1.5 font-medium">ID</th>
                      <th className="py-1.5 font-medium">Area</th>
                      <th className="py-1.5 font-medium">Issue</th>
                      <th className="py-1.5 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EDF2F7]">
                    {data.panels.recent_complaints.map((c: any) => (
                      <tr key={c.id}>
                        <td className="py-2 font-semibold">{c.complaint_number}</td>
                        <td className="py-2">{c.area_name}</td>
                        <td className="py-2 capitalize">{c.category.replace(/_/g, ' ')}</td>
                        <td className="py-2">
                          <StatusBadge status={c.status} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        <div className="neer-card p-4 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-sm font-bold text-[#0F2942] flex items-center gap-2">
                <BarChart2 className="w-4 h-4 text-[#0F8A9C]" /> Household Consumption (Today)
              </h2>
              <Link to="/household-usage" className="text-xs font-semibold text-[#1E4D7B] hover:underline">
                Details →
              </Link>
            </div>

            {data.panels.consumption_summary.has_readings ? (
              <div className="flex items-end justify-between gap-4">
                <div>
                  <div className="text-2xl font-bold text-[#0F2942]">
                    {data.panels.consumption_summary.today_kl} KL
                  </div>
                  <div className="text-xs text-[#5B6F84]">
                    across {data.panels.consumption_summary.meters_registered} metered streets
                  </div>
                </div>
                {dailyBars.length > 0 && (
                  <div className="flex items-end gap-1.5 h-16 flex-1 justify-end">
                    {dailyBars.map((b, i) => (
                      <div key={i} className="flex flex-col items-center gap-0.5 flex-1 max-w-[20px]">
                        <div
                          title={`${b.day}: ${b.kl} KL`}
                          className="w-full rounded-t bg-[#0F8A9C]"
                          style={{ height: `${Math.max(12, Math.round((b.kl / maxBarKl) * 52))}px` }}
                        />
                        <span className="text-[9px] text-[#5B6F84] truncate">{b.day.split(' ')[0]}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <p className="text-xs text-[#5B6F84] py-4">
                Unavailable — {data.panels.consumption_summary.meters_registered} meter(s) registered with no readings today.
              </p>
            )}
          </div>

          <div className="mt-3 pt-3 border-t border-[#EDF2F7] grid grid-cols-2 gap-2 text-xs">
            <Link to="/anomalies" className="p-2 rounded bg-[#F8FAFC] hover:bg-[#EFF5FB] border border-[#EDF2F7]">
              <div className="text-[#5B6F84]">Active Anomalies</div>
              <div className="font-bold text-[#0F2942] mt-0.5">{data.panels.recent_anomalies.length}</div>
            </Link>
            <Link to="/analytics" className="p-2 rounded bg-[#F8FAFC] hover:bg-[#EFF5FB] border border-[#EDF2F7]">
              <div className="text-[#5B6F84]">Street &amp; Speed Analytics</div>
              <div className="font-bold text-[#1E4D7B] mt-0.5">View Report →</div>
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
};
