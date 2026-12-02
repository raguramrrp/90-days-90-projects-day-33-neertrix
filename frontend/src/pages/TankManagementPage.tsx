import React, { useCallback, useEffect, useState } from 'react';
import { OctagonAlert, Play, Settings2, Square } from 'lucide-react';
import { ConfirmCommandModal } from '../components/ConfirmCommandModal';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';
import { PumpAsset, TankAsset } from '../types';

export const TankManagementPage: React.FC = () => {
  const [tanks, setTanks] = useState<TankAsset[]>([]);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [editingTank, setEditingTank] = useState<TankAsset | null>(null);
  const [autoStart, setAutoStart] = useState(30);
  const [autoStop, setAutoStop] = useState(88);
  const [autoEnabled, setAutoEnabled] = useState(false);

  const [pumpConfirm, setPumpConfirm] = useState<{
    pump: PumpAsset;
    action: 'start' | 'stop' | 'emergency_stop';
    checks: any;
  } | null>(null);

  const load = useCallback(async () => {
    try {
      const res = await api.get<TankAsset[]>('/tanks');
      setTanks(res);
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const saveAutoConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingTank) return;
    try {
      await api.patch(`/tanks/${editingTank.id}`, {
        auto_fill_start_pct: autoStart,
        auto_fill_stop_pct: autoStop,
        auto_control_enabled: autoEnabled,
      });
      setEditingTank(null);
      setMsg({ type: 'ok', text: `Updated automatic motor thresholds for ${editingTank.name}.` });
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  const previewPumpAction = async (pump: PumpAsset, action: 'start' | 'stop' | 'emergency_stop') => {
    setMsg(null);
    try {
      const res = await api.post<any>(`/pumps/${pump.id}/operate`, { action, confirm: false });
      setPumpConfirm({ pump, action, checks: res.safety_checks });
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message || 'Motor safety interlock blocked action.' });
    }
  };

  const executePumpAction = async () => {
    if (!pumpConfirm) return;
    try {
      const res = await api.post<any>(`/pumps/${pumpConfirm.pump.id}/operate`, {
        action: pumpConfirm.action,
        confirm: true,
      });
      setMsg({
        type: 'ok',
        text: `Command ${res.command?.command_uid}: ${res.command?.state?.toUpperCase()}`,
      });
      setPumpConfirm(null);
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
      setPumpConfirm(null);
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-[#0F2942]">Tank &amp; Motor Automation</h1>
        <p className="text-xs text-[#5B6F84]">
          Configured overhead tanks, live volume tracking, overflow &amp; dry-run protection, and motor controller interlocks.
        </p>
      </div>

      {msg && (
        <StateBanner variant={msg.type === 'ok' ? 'empty' : 'error'} title={msg.type === 'ok' ? 'Operation Update' : 'Blocked / Error'} description={msg.text} />
      )}

      {loading ? (
        <div className="neer-card p-6 text-sm text-[#5B6F84]">Loading tanks...</div>
      ) : tanks.length === 0 ? (
        <StateBanner
          variant="empty"
          title="No Tanks Registered"
          description="Register verified overhead tanks or reservoirs in Administration → Network & Geo Setup before configuring motor automation."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          {tanks.map((t) => (
            <div key={t.id} className="neer-card p-4 space-y-4">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold text-[#0F2942]">{t.name}</h2>
                  <p className="text-xs text-[#5B6F84]">
                    {t.tank_code} · Max Capacity: {t.capacity_liters.toLocaleString('en-IN')} L
                  </p>
                </div>
                <StatusBadge status={t.sensor_status} />
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs bg-[#F8FAFC] p-3 rounded border border-[#EDF2F7]">
                <div>
                  <div className="text-[#5B6F84]">Water Level</div>
                  <div className="font-bold text-sm text-[#0F2942]">
                    {t.current_level_pct !== null && t.current_level_pct !== undefined ? `${t.current_level_pct}%` : 'Unavailable'}
                  </div>
                </div>
                <div>
                  <div className="text-[#5B6F84]">Available Volume</div>
                  <div className="font-bold text-sm text-[#0F2942]">
                    {t.current_volume_liters !== null && t.current_volume_liters !== undefined
                      ? `${Math.round(t.current_volume_liters).toLocaleString('en-IN')} L`
                      : 'Unavailable'}
                  </div>
                </div>
                <div>
                  <div className="text-[#5B6F84]">Inlet / Outlet</div>
                  <div className="font-semibold text-[#0F2942]">
                    {t.inlet_flow_lpm ?? '—'} / {t.outlet_flow_lpm ?? '—'} L/m
                  </div>
                </div>
                <div>
                  <div className="text-[#5B6F84]">Auto Fill Range</div>
                  <div className="font-semibold text-[#0F2942]">
                    {t.auto_fill_start_pct}% → {t.auto_fill_stop_pct}%
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <span className="text-[#5B6F84]">
                  Auto Motor Control: <strong>{t.auto_control_enabled ? 'ENABLED' : 'MANUAL ONLY'}</strong> · Overflow Guard:{' '}
                  <strong>{t.overflow_protection_enabled ? 'ON' : 'OFF'}</strong>
                </span>
                <button
                  type="button"
                  onClick={() => {
                    setEditingTank(t);
                    setAutoStart(t.auto_fill_start_pct ?? 30);
                    setAutoStop(t.auto_fill_stop_pct ?? 88);
                    setAutoEnabled(Boolean(t.auto_control_enabled));
                  }}
                  className="neer-btn-secondary text-xs py-1 px-2.5"
                >
                  <Settings2 className="w-3.5 h-3.5" /> Configure Thresholds
                </button>
              </div>

              <div className="border-t border-[#EDF2F7] pt-3 space-y-2">
                <h3 className="text-xs font-bold text-[#0F2942]">Connected Motors / Pumps</h3>
                {!t.pumps || t.pumps.length === 0 ? (
                  <p className="text-xs text-[#5B6F84]">No motor controller assigned to this tank.</p>
                ) : (
                  t.pumps.map((p) => (
                    <div key={p.id} className="p-2.5 rounded border border-[#DCE4EE] bg-white flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                      <div className="text-xs">
                        <div className="font-semibold text-[#0F2942] flex items-center gap-2">
                          <span>{p.name} ({p.pump_code})</span>
                          <StatusBadge status={p.confirmed_state} />
                        </div>
                        <div className="text-[11px] text-[#5B6F84] mt-0.5">
                          Connectivity: {p.connectivity_status} · Min/Max Run: {p.min_run_minutes}/{p.max_run_minutes}m · Restart Delay: {p.restart_delay_seconds}s
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          disabled={p.connectivity_status !== 'online'}
                          onClick={() => previewPumpAction(p, 'start')}
                          className="neer-btn-primary text-xs py-1 px-2.5"
                        >
                          <Play className="w-3 h-3" /> Start
                        </button>
                        <button
                          type="button"
                          disabled={p.connectivity_status !== 'online'}
                          onClick={() => previewPumpAction(p, 'stop')}
                          className="neer-btn-secondary text-xs py-1 px-2.5"
                        >
                          <Square className="w-3 h-3" /> Stop
                        </button>
                        <button
                          type="button"
                          disabled={p.connectivity_status !== 'online'}
                          onClick={() => previewPumpAction(p, 'emergency_stop')}
                          className="neer-btn-danger text-xs py-1 px-2.5"
                        >
                          <OctagonAlert className="w-3 h-3" /> E-Stop
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      {editingTank && (
        <div className="fixed inset-0 z-[1200] bg-[#0F2942]/45 flex items-center justify-center p-4">
          <form onSubmit={saveAutoConfig} className="neer-card max-w-md w-full p-5 space-y-4">
            <h3 className="text-sm font-bold text-[#0F2942]">Configure Auto-Fill Thresholds — {editingTank.name}</h3>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="block font-medium mb-1">Auto Start Level (%)</label>
                <input type="number" min={5} max={90} value={autoStart} onChange={(e) => setAutoStart(Number(e.target.value))} className="neer-input" />
              </div>
              <div>
                <label className="block font-medium mb-1">Auto Stop Level (%)</label>
                <input type="number" min={10} max={98} value={autoStop} onChange={(e) => setAutoStop(Number(e.target.value))} className="neer-input" />
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs font-medium text-[#0F2942]">
              <input type="checkbox" checked={autoEnabled} onChange={(e) => setAutoEnabled(e.target.checked)} />
              Enable automatic motor filling between configured thresholds
            </label>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setEditingTank(null)} className="neer-btn-secondary text-xs">Cancel</button>
              <button type="submit" className="neer-btn-primary text-xs">Save Configuration</button>
            </div>
          </form>
        </div>
      )}

      <ConfirmCommandModal
        open={!!pumpConfirm}
        title="Confirm Pump / Motor Command"
        targetAsset={pumpConfirm ? `${pumpConfirm.pump.name} (${pumpConfirm.pump.pump_code})` : ''}
        requestedAction={pumpConfirm?.action || ''}
        safetySummary={pumpConfirm?.checks}
        onCancel={() => setPumpConfirm(null)}
        onConfirm={executePumpAction}
      />
    </div>
  );
};
