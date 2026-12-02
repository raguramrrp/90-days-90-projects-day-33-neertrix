import React, { useCallback, useEffect, useState } from 'react';
import { Lock } from 'lucide-react';
import { PlotlyChart } from '../components/PlotlyChart';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export const HouseholdUsagePage: React.FC = () => {
  const [summary, setSummary] = useState<any | null>(null);
  const [detail, setDetail] = useState<{ privacy_mode: string; items: any[]; message?: string } | null>(null);
  const [zones, setZones] = useState<any[]>([]);
  const [zoneFilter, setZoneFilter] = useState<string>('');
  const [streetFilter, setStreetFilter] = useState<string>('');

  const load = useCallback(async () => {
    const q = zoneFilter ? `?zone_id=${zoneFilter}` : '';
    const dq = new URLSearchParams();
    if (zoneFilter) dq.set('zone_id', zoneFilter);
    if (streetFilter.trim()) dq.set('street', streetFilter.trim());
    const [s, d, z] = await Promise.all([
      api.get<any>(`/households/summary${q}`),
      api.get<any>(`/households${dq.toString() ? `?${dq.toString()}` : ''}`),
      api.get<any[]>('/geography/zones'),
    ]);
    setSummary(s);
    setDetail(d);
    setZones(z);
  }, [zoneFilter, streetFilter]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-[#0F2942]">Household-Level Water Usage</h1>
          <p className="text-xs text-[#5B6F84]">
            Zone-aggregated water usage and privacy-protected smart meter monitoring.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <select value={zoneFilter} onChange={(e) => setZoneFilter(e.target.value)} className="neer-input w-44 text-xs">
            <option value="">All Zones</option>
            {zones.map((z) => <option key={z.id} value={z.id}>{z.name}</option>)}
          </select>
          <input
            type="text"
            value={streetFilter}
            onChange={(e) => setStreetFilter(e.target.value)}
            placeholder="Filter by street..."
            className="neer-input w-44 text-xs"
          />
        </div>
      </div>

      {summary && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="neer-card p-3.5">
            <div className="text-xs text-[#5B6F84]">Daily Aggregate</div>
            <div className="text-lg font-bold text-[#0F2942] mt-0.5">{(summary.daily_consumption_liters / 1000).toFixed(2)} KL</div>
          </div>
          <div className="neer-card p-3.5">
            <div className="text-xs text-[#5B6F84]">Weekly Aggregate</div>
            <div className="text-lg font-bold text-[#0F2942] mt-0.5">{(summary.weekly_consumption_liters / 1000).toFixed(2)} KL</div>
          </div>
          <div className="neer-card p-3.5">
            <div className="text-xs text-[#5B6F84]">30-Day Aggregate</div>
            <div className="text-lg font-bold text-[#0F2942] mt-0.5">{(summary.monthly_consumption_liters / 1000).toFixed(2)} KL</div>
          </div>
          <div className="neer-card p-3.5">
            <div className="text-xs text-[#5B6F84]">Meters (Active / Inactive)</div>
            <div className="text-lg font-bold text-[#0F2942] mt-0.5">
              {summary.active_meters} / {summary.inactive_or_disconnected_meters}
            </div>
          </div>
        </div>
      )}

      <div className="neer-card p-4">
        <h2 className="text-sm font-bold text-[#0F2942] mb-2">Daily Zone Consumption Trend (KL)</h2>
        {!summary?.daily_trend?.length ? (
          <p className="text-xs text-[#5B6F84] py-6 text-center">No smart meter consumption readings recorded yet.</p>
        ) : (
          <PlotlyChart
            data={[
              {
                x: summary.daily_trend.map((d: any) => d.date),
                y: summary.daily_trend.map((d: any) => d.kiloliters),
                type: 'bar',
                marker: { color: '#0F8A9C' },
              },
            ]}
            layout={{ yaxis: { title: 'Consumption (KL)' } }}
          />
        )}
      </div>

      {detail?.privacy_mode === 'aggregated_only' ? (
        <StateBanner
          variant="permission_denied"
          title="Household Privacy Protection Active"
          description={detail.message || 'Individual household meter details are restricted to authorised roles. Showing aggregated zone metrics only.'}
        />
      ) : (
        <div className="neer-card p-4 overflow-x-auto">
          <h2 className="text-sm font-bold text-[#0F2942] mb-3 flex items-center gap-2">
            <Lock className="w-4 h-4 text-[#1E4D7B]" /> Authorised Household Meter Details
          </h2>
          {!detail?.items?.length ? (
            <p className="text-xs text-[#5B6F84]">No household meters match the selected filter.</p>
          ) : (
            <table className="w-full text-xs">
              <thead className="border-b border-[#DCE4EE] text-[#5B6F84]">
                <tr>
                  <th className="text-left py-2">Household Ref</th>
                  <th className="text-left py-2">Meter ID</th>
                  <th className="text-left py-2">Zone / Street</th>
                  <th className="text-left py-2">Current Reading</th>
                  <th className="text-left py-2">Previous</th>
                  <th className="text-left py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EDF2F7]">
                {detail.items.map((h) => (
                  <tr key={h.id}>
                    <td className="py-2 font-semibold">{h.household_ref}</td>
                    <td className="py-2 font-mono">{h.meter_id}</td>
                    <td className="py-2">{h.zone_name} · {h.street_name}</td>
                    <td className="py-2">{h.current_reading_liters !== null ? `${h.current_reading_liters} L` : 'Unavailable'}</td>
                    <td className="py-2">{h.previous_reading_liters !== null ? `${h.previous_reading_liters} L` : '—'}</td>
                    <td className="py-2"><StatusBadge status={h.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}
    </div>
  );
};
