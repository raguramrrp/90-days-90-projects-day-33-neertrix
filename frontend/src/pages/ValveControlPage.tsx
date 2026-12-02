import React, { useCallback, useEffect, useState } from 'react';
import { Play, Square, XCircle } from 'lucide-react';
import { ConfirmCommandModal } from '../components/ConfirmCommandModal';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { ValveAsset } from '../types';

export const ValveControlPage: React.FC = () => {
  const [valves, setValves] = useState<ValveAsset[]>([]);
  const [commands, setCommands] = useState<any[]>([]);
  const [posMap, setPosMap] = useState<Record<number, number>>({});
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [preview, setPreview] = useState<{
    valve: ValveAsset;
    action: 'open' | 'close' | 'set_position';
    positionPct?: number;
    data: any;
  } | null>(null);

  const load = useCallback(async () => {
    try {
      const [v, c] = await Promise.all([
        api.get<ValveAsset[]>('/valves'),
        api.get<any[]>('/commands?target_type=valve&limit=25'),
      ]);
      setValves(v);
      setCommands(c);
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const requestPreview = async (valve: ValveAsset, action: 'open' | 'close' | 'set_position') => {
    setMsg(null);
    const pos = action === 'set_position' ? posMap[valve.id] ?? 50 : undefined;
    try {
      const res = await api.post<any>(`/commands/valves/${valve.id}/operate`, {
        action,
        position_pct: pos,
        confirm: false,
      });
      setPreview({ valve, action, positionPct: pos, data: res.command_preview });
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  const executeConfirmed = async () => {
    if (!preview) return;
    try {
      const res = await api.post<any>(`/commands/valves/${preview.valve.id}/operate`, {
        action: preview.action,
        position_pct: preview.positionPct,
        confirm: true,
      });
      setMsg({
        type: 'ok',
        text: `Command ${res.command?.command_uid} -> ${res.command?.state?.toUpperCase()}`,
      });
      setPreview(null);
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
      setPreview(null);
    }
  };

  const cancelPending = async (uid: string) => {
    try {
      await api.post(`/commands/${uid}/cancel`);
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-[#0F2942]">Motorised Valve Control</h1>
        <p className="text-xs text-[#5B6F84]">
          Remote valve operation with 15-step safety verification, downstream pressure protection, and feedback confirmation.
        </p>
      </div>

      {msg && (
        <StateBanner variant={msg.type === 'ok' ? 'empty' : 'error'} title={msg.type === 'ok' ? 'Command Status' : 'Operation Blocked'} description={msg.text} />
      )}

      {valves.length === 0 ? (
        <StateBanner
          variant="empty"
          title="No Valves Registered"
          description="Register motorised or manual valves in Administration → Network & Geo Setup."
        />
      ) : (
        <div className="neer-card overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-[#F8FAFC] border-b border-[#DCE4EE] text-[#5B6F84]">
              <tr>
                <th className="text-left px-4 py-2.5">Valve</th>
                <th className="text-left px-4 py-2.5">Type</th>
                <th className="text-left px-4 py-2.5">Confirmed State</th>
                <th className="text-left px-4 py-2.5">Up / Down Pressure</th>
                <th className="text-left px-4 py-2.5">Connectivity</th>
                <th className="text-left px-4 py-2.5">Controls</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDF2F7]">
              {valves.map((v) => {
                const controllable = v.valve_type !== 'manual' && v.connectivity_status === 'online' && !v.maintenance_lockout;
                return (
                  <tr key={v.id}>
                    <td className="px-4 py-2.5 font-semibold text-[#0F2942]">
                      {v.name} <span className="text-[#5B6F84] font-normal">({v.valve_code})</span>
                    </td>
                    <td className="px-4 py-2.5 capitalize">{v.valve_type}</td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={v.confirmed_state} />
                      {v.confirmed_position_pct !== null && v.confirmed_position_pct !== undefined && (
                        <span className="ml-1.5 text-[#5B6F84]">{v.confirmed_position_pct}%</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5">
                      {v.upstream_pressure_bar ?? '—'} / {v.downstream_pressure_bar ?? '—'} bar
                    </td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={v.connectivity_status} />
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          disabled={!controllable}
                          onClick={() => requestPreview(v, 'open')}
                          className="neer-btn-primary text-[11px] py-1 px-2"
                        >
                          <Play className="w-3 h-3" /> Open
                        </button>
                        <button
                          type="button"
                          disabled={!controllable}
                          onClick={() => requestPreview(v, 'close')}
                          className="neer-btn-danger text-[11px] py-1 px-2"
                        >
                          <Square className="w-3 h-3" /> Close
                        </button>
                        {v.supports_position_control && (
                          <div className="flex items-center gap-1">
                            <input
                              type="number"
                              min={0}
                              max={100}
                              value={posMap[v.id] ?? 50}
                              onChange={(e) => setPosMap((m) => ({ ...m, [v.id]: Number(e.target.value) }))}
                              className="neer-input w-14 py-0.5 text-[11px]"
                            />
                            <button
                              type="button"
                              disabled={!controllable}
                              onClick={() => requestPreview(v, 'set_position')}
                              className="neer-btn-secondary text-[11px] py-1 px-2"
                            >
                              Set %
                            </button>
                          </div>
                        )}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Command History */}
      <div className="neer-card p-4">
        <h2 className="text-sm font-bold text-[#0F2942] mb-3">Recent Valve Command History</h2>
        {commands.length === 0 ? (
          <p className="text-xs text-[#5B6F84]">No valve commands have been issued yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="border-b border-[#DCE4EE] text-[#5B6F84]">
                <tr>
                  <th className="text-left py-2">Command UID</th>
                  <th className="text-left py-2">Target ID</th>
                  <th className="text-left py-2">Action</th>
                  <th className="text-left py-2">State</th>
                  <th className="text-left py-2">Details</th>
                  <th className="text-left py-2">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EDF2F7]">
                {commands.map((c) => (
                  <tr key={c.id}>
                    <td className="py-2 font-mono">{c.command_uid}</td>
                    <td className="py-2">Valve #{c.target_id}</td>
                    <td className="py-2 uppercase font-semibold">{c.action}</td>
                    <td className="py-2"><StatusBadge status={c.state} /></td>
                    <td className="py-2 text-[#5B6F84]">{c.failure_reason || '—'}</td>
                    <td className="py-2">
                      {['pending', 'sent', 'acknowledged', 'executing'].includes(c.state) && (
                        <button type="button" onClick={() => cancelPending(c.command_uid)} className="text-[#DC2626] hover:underline flex items-center gap-1">
                          <XCircle className="w-3.5 h-3.5" /> Cancel
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmCommandModal
        open={!!preview}
        title="Confirm Valve Operation"
        targetAsset={preview?.data?.target_asset || ''}
        requestedAction={preview?.action || ''}
        safetySummary={preview?.data?.safety_checks}
        warnings={preview?.data?.safety_checks?.warnings}
        onCancel={() => setPreview(null)}
        onConfirm={executeConfirmed}
      />
    </div>
  );
};
