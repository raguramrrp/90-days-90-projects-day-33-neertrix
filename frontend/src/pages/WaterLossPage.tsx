import React, { useEffect, useState } from 'react';
import { StateBanner } from '../components/StateBanner';
import { api } from '../services/api';

export const WaterLossPage: React.FC = () => {
  const [wb, setWb] = useState<any | null>(null);
  const [zones, setZones] = useState<any[]>([]);
  const [zoneId, setZoneId] = useState('');

  useEffect(() => {
    api.get<any[]>('/geography/zones').then(setZones).catch(() => {});
  }, []);

  useEffect(() => {
    api.get<any>(`/water-balance${zoneId ? `?zone_id=${zoneId}` : ''}`).then(setWb).catch(() => {});
  }, [zoneId]);

  if (!wb) return <div className="neer-card p-6 text-sm text-[#5B6F84]">Calculating water balance...</div>;

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-[#0F2942]">Water Balance &amp; Loss Intelligence</h1>
          <p className="text-xs text-[#5B6F84]">Consistent supply vs storage vs metered household consumption accounting (24-hour window).</p>
        </div>
        <select value={zoneId} onChange={(e) => setZoneId(e.target.value)} className="neer-input w-48 text-xs">
          <option value="">All Zones</option>
          {zones.map((z) => <option key={z.id} value={z.id}>{z.name}</option>)}
        </select>
      </div>

      <StateBanner
        variant={wb.data_complete ? 'empty' : 'disconnected'}
        title={wb.data_complete ? 'Water Balance Complete' : 'Incomplete Dataset Notice'}
        description={wb.uncertainty_note}
      />

      <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
        <div className="neer-card p-3.5">
          <div className="text-xs text-[#5B6F84]">Incoming Water</div>
          <div className="text-base font-bold mt-0.5">{wb.total_incoming_liters.toLocaleString('en-IN')} L</div>
        </div>
        <div className="neer-card p-3.5">
          <div className="text-xs text-[#5B6F84]">Storage Delta</div>
          <div className="text-base font-bold mt-0.5">{wb.tank_storage_delta_liters.toLocaleString('en-IN')} L</div>
        </div>
        <div className="neer-card p-3.5">
          <div className="text-xs text-[#5B6F84]">Outgoing Supply</div>
          <div className="text-base font-bold mt-0.5">{wb.total_outgoing_liters.toLocaleString('en-IN')} L</div>
        </div>
        <div className="neer-card p-3.5">
          <div className="text-xs text-[#5B6F84]">Metered Household</div>
          <div className="text-base font-bold mt-0.5">{wb.measured_household_liters.toLocaleString('en-IN')} L</div>
        </div>
        <div className="neer-card p-3.5">
          <div className="text-xs text-[#5B6F84]">Unaccounted Water</div>
          <div className="text-base font-bold mt-0.5">{wb.unaccounted_for_water_liters.toLocaleString('en-IN')} L</div>
        </div>
        <div className="neer-card p-3.5">
          <div className="text-xs text-[#5B6F84]">Est. Loss %</div>
          <div className="text-base font-bold mt-0.5">{wb.estimated_loss_pct !== null ? `${wb.estimated_loss_pct}%` : 'Unavailable'}</div>
        </div>
      </div>

      <div className="neer-card p-4 overflow-x-auto">
        <h2 className="text-sm font-bold text-[#0F2942] mb-3">Zone-Level Water Balance</h2>
        {!wb.zone_breakdown?.length ? (
          <p className="text-xs text-[#5B6F84]">No zones registered.</p>
        ) : (
          <table className="w-full text-xs">
            <thead className="border-b border-[#DCE4EE] text-[#5B6F84]">
              <tr>
                <th className="text-left py-2">Zone</th>
                <th className="text-left py-2">Outgoing (L)</th>
                <th className="text-left py-2">Consumed (L)</th>
                <th className="text-left py-2">Unaccounted (L)</th>
                <th className="text-left py-2">Est. Loss %</th>
                <th className="text-left py-2">Data Completeness</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDF2F7]">
              {wb.zone_breakdown.map((z: any) => (
                <tr key={z.zone_id}>
                  <td className="py-2 font-semibold">{z.zone_name}</td>
                  <td className="py-2">{z.outgoing_liters.toLocaleString('en-IN')}</td>
                  <td className="py-2">{z.consumed_liters.toLocaleString('en-IN')}</td>
                  <td className="py-2">{z.unaccounted_liters.toLocaleString('en-IN')}</td>
                  <td className="py-2">{z.estimated_loss_pct !== null ? `${z.estimated_loss_pct}%` : 'Unavailable'}</td>
                  <td className="py-2">{z.data_complete ? 'Complete' : 'Incomplete'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
};
