import React, { useCallback, useEffect, useState } from 'react';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export const PressureManagementPage: React.FC = () => {
  const [summary, setSummary] = useState<any | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [editing, setEditing] = useState<{ zoneId: number; min: number; max: number } | null>(null);

  const load = useCallback(() => {
    api.get<any>('/pressure/summary').then(setSummary).catch((e) => setMsg(e.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const saveTargets = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    try {
      await api.patch(`/pressure/zones/${editing.zoneId}?target_min_bar=${editing.min}&target_max_bar=${editing.max}`);
      setEditing(null);
      load();
    } catch (err: any) {
      setMsg(err.message);
    }
  };

  if (!summary) return <div className="neer-card p-6 text-sm text-[#5B6F84]">Loading pressure management...</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-[#0F2942]">Pressure Management</h1>
        <p className="text-xs text-[#5B6F84]">
          Configure target pressure bounds per zone and monitor pressure-control equipment availability.
        </p>
      </div>

      {!summary.has_pressure_control_hardware && (
        <StateBanner
          variant="disconnected"
          title="No Automated Pressure-Control Hardware Connected"
          description="No VFD pumps or controllable PRV actuators are currently online. Changing software target ranges updates monitoring thresholds only and does not physically alter line pressure."
        />
      )}

      {msg && <StateBanner variant="error" title="Error" description={msg} />}

      <div className="neer-card p-4 overflow-x-auto">
        <h2 className="text-sm font-bold text-[#0F2942] mb-3">Zone Pressure Targets</h2>
        {summary.zones.length === 0 ? (
          <p className="text-xs text-[#5B6F84]">No distribution zones configured yet.</p>
        ) : (
          <table className="w-full text-xs">
            <thead className="border-b border-[#DCE4EE] text-[#5B6F84]">
              <tr>
                <th className="text-left py-2">Zone</th>
                <th className="text-left py-2">Current Pressure</th>
                <th className="text-left py-2">Target Range</th>
                <th className="text-left py-2">Variation</th>
                <th className="text-left py-2">Compliance</th>
                <th className="text-left py-2">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDF2F7]">
              {summary.zones.map((z: any) => (
                <tr key={z.zone_id}>
                  <td className="py-2 font-semibold">{z.name} ({z.code})</td>
                  <td className="py-2">{z.current_pressure_bar !== null ? `${z.current_pressure_bar} bar` : 'Unavailable'}</td>
                  <td className="py-2">{z.target_min_bar} – {z.target_max_bar} bar</td>
                  <td className="py-2">{z.pressure_variation_bar !== null ? `${z.pressure_variation_bar} bar` : '—'}</td>
                  <td className="py-2">
                    <StatusBadge status={z.in_range === true ? 'normal' : z.in_range === false ? 'attention' : 'disconnected'} />
                  </td>
                  <td className="py-2">
                    <button
                      type="button"
                      onClick={() => setEditing({ zoneId: z.zone_id, min: z.target_min_bar, max: z.target_max_bar })}
                      className="neer-btn-secondary text-[11px] py-1 px-2"
                    >
                      Edit Target
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {editing && (
        <form onSubmit={saveTargets} className="neer-card p-4 max-w-md space-y-3">
          <h3 className="text-sm font-bold">Update Zone Target Pressure</h3>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="block mb-1 font-medium">Min (bar)</label>
              <input type="number" step="0.1" value={editing.min} onChange={(e) => setEditing({ ...editing, min: Number(e.target.value) })} className="neer-input" />
            </div>
            <div>
              <label className="block mb-1 font-medium">Max (bar)</label>
              <input type="number" step="0.1" value={editing.max} onChange={(e) => setEditing({ ...editing, max: Number(e.target.value) })} className="neer-input" />
            </div>
          </div>
          <div className="flex gap-2">
            <button type="submit" className="neer-btn-primary text-xs">Save Targets</button>
            <button type="button" onClick={() => setEditing(null)} className="neer-btn-secondary text-xs">Cancel</button>
          </div>
        </form>
      )}
    </div>
  );
};
