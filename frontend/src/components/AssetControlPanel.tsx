import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CheckCircle2, Info, Play, RefreshCw, ShieldCheck, Square, XCircle } from 'lucide-react';
import { api } from '../services/api';
import { ConfirmCommandModal } from './ConfirmCommandModal';
import { SelectedMapAsset } from './NetworkMapCanvas';
import { StatusBadge } from './StatusBadge';

interface AssetControlPanelProps {
  selected: SelectedMapAsset | null;
  onActionCompleted: () => void;
}

export const AssetControlPanel: React.FC<AssetControlPanelProps> = ({ selected, onActionCompleted }) => {
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<{ type: 'ok' | 'err'; msg: string } | null>(null);
  const [previewData, setPreviewData] = useState<{
    action: string;
    targetAsset: string;
    safetyChecks: any;
    warnings: string[];
    positionPct?: number;
  } | null>(null);
  const [positionInput, setPositionInput] = useState<number>(50);

  if (!selected) {
    return (
      <div className="neer-card p-5 flex flex-col justify-between h-full">
        <div className="space-y-3">
          <div className="flex items-center justify-between border-b border-[#EDF2F7] pb-3">
            <h3 className="text-sm font-bold text-[#0F2942]">Asset Control &amp; Safety Panel</h3>
            <StatusBadge status="online" />
          </div>
          <p className="text-xs text-[#5B6F84] leading-relaxed">
            Click any motorised valve, overhead tank, pump station, or pipeline on the Shanthi Nagar map to inspect telemetry, interlock status, and field controls.
          </p>
        </div>
        <div className="mt-4 pt-3 border-t border-[#EDF2F7] flex flex-col gap-2">
          <button type="button" onClick={() => navigate('/valves')} className="neer-btn-primary w-full">
            Open Valve Control Console
          </button>
          <button type="button" onClick={() => navigate('/tanks')} className="neer-btn-secondary w-full">
            Open Tank &amp; Motor Control
          </button>
        </div>
      </div>
    );
  }

  const { kind, asset } = selected;

  const requestValveOperation = async (action: 'open' | 'close' | 'set_position', positionPct?: number) => {
    setBusy(true);
    setFeedback(null);
    try {
      const res = await api.post<any>(`/commands/valves/${asset.id}/operate`, {
        action,
        position_pct: positionPct,
        confirm: false,
      });
      setPreviewData({
        action: action === 'set_position' ? `SET POSITION (${positionPct}%)` : action.toUpperCase(),
        targetAsset: res.command_preview.target_asset,
        safetyChecks: res.command_preview.safety_checks,
        warnings: res.command_preview.safety_checks?.warnings || [],
        positionPct,
      });
    } catch (err: any) {
      setFeedback({ type: 'err', msg: err.message || 'Safety interlock blocked operation.' });
    } finally {
      setBusy(false);
    }
  };

  const confirmValveOperation = async () => {
    if (!previewData) return;
    setBusy(true);
    try {
      const rawAction = previewData.action.startsWith('SET POSITION')
        ? 'set_position'
        : previewData.action.toLowerCase();
      const res = await api.post<any>(`/commands/valves/${asset.id}/operate`, {
        action: rawAction,
        position_pct: previewData.positionPct,
        confirm: true,
      });
      setPreviewData(null);
      setFeedback({
        type: 'ok',
        msg: `${asset.code || asset.valve_code}: ${res.command?.state?.toUpperCase()}${res.command?.failure_reason ? ` (${res.command.failure_reason})` : ''}`,
      });
      onActionCompleted();
    } catch (err: any) {
      setPreviewData(null);
      setFeedback({ type: 'err', msg: err.message || 'Operation failed.' });
    } finally {
      setBusy(false);
    }
  };

  if (kind === 'valve') {
    const isConnected = asset.connectivity_status === 'online';
    return (
      <div className="neer-card p-4 flex flex-col justify-between gap-3 h-full">
        <div className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-bold text-[#0F2942] truncate">
              Selected Valve - {asset.code || asset.valve_code}
            </h3>
            <StatusBadge status={asset.connectivity_status} />
          </div>

          <div
            className={`px-3 py-2 rounded-md border text-xs font-bold flex items-center justify-between ${
              asset.confirmed_state === 'open'
                ? 'bg-[#DCFCE7] border-[#BBF7D0] text-[#15803D]'
                : asset.confirmed_state === 'closed'
                ? 'bg-[#FEE2E2] border-[#FECACA] text-[#B91C1C]'
                : 'bg-[#F1F5F9] border-[#CBD5E1] text-[#334155]'
            }`}
          >
            <span>{asset.confirmed_state.toUpperCase()}</span>
            {asset.confirmed_position_pct !== null && asset.confirmed_position_pct !== undefined && (
              <span>{asset.confirmed_position_pct}%</span>
            )}
          </div>

          <div className="text-xs space-y-1.5 text-[#0F2942]">
            <div className="flex justify-between">
              <span className="text-[#5B6F84]">Name</span>
              <span className="font-medium text-right">{asset.name}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-[#5B6F84]">Upstream Pressure</span>
              <span className="font-medium">
                {asset.upstream_pressure_bar !== null && asset.upstream_pressure_bar !== undefined
                  ? `${asset.upstream_pressure_bar} bar`
                  : 'Unavailable'}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-[#5B6F84]">Downstream Pressure</span>
              <span className="font-medium">
                {asset.downstream_pressure_bar !== null && asset.downstream_pressure_bar !== undefined
                  ? `${asset.downstream_pressure_bar} bar`
                  : 'Unavailable'}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-[#5B6F84]">Last Operation</span>
              <span className="font-medium">
                {asset.last_operation_ist ? new Date(asset.last_operation_ist).toLocaleString('en-IN') : 'None recorded'}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2 pt-1">
            <button
              type="button"
              disabled={busy || !isConnected || asset.valve_type === 'manual'}
              onClick={() => requestValveOperation('open')}
              className="neer-btn-primary text-xs py-2"
            >
              <Play className="w-3.5 h-3.5" /> OPEN VALVE
            </button>
            <button
              type="button"
              disabled={busy || !isConnected || asset.valve_type === 'manual'}
              onClick={() => requestValveOperation('close')}
              className="neer-btn-danger text-xs py-2"
            >
              <Square className="w-3.5 h-3.5" /> CLOSE VALVE
            </button>
          </div>

          {asset.supports_position_control && (
            <div className="flex items-center gap-2">
              <input
                type="number"
                min={0}
                max={100}
                value={positionInput}
                onChange={(e) => setPositionInput(Number(e.target.value))}
                aria-label="Valve opening percentage"
                className="neer-input w-20 text-xs"
              />
              <button
                type="button"
                disabled={busy || !isConnected}
                onClick={() => requestValveOperation('set_position', positionInput)}
                className="neer-btn-secondary flex-1 text-xs"
              >
                Set Opening %
              </button>
            </div>
          )}

          <button
            type="button"
            onClick={() => navigate('/rerouting')}
            className="neer-btn-secondary w-full text-xs"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Reroute Flow
          </button>

          <div className="border-t border-[#EDF2F7] pt-2.5 space-y-1.5">
            <p className="text-xs font-bold text-[#0F2942] flex items-center gap-1.5">
              <ShieldCheck className="w-4 h-4 text-[#1E4D7B]" /> Safety Interlock Check
            </p>
            <div className="space-y-1 text-xs">
              <div className="flex items-center gap-2">
                {isConnected ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-[#15803D]" />
                ) : (
                  <XCircle className="w-3.5 h-3.5 text-[#DC2626]" />
                )}
                <span>Controller Connectivity {isConnected ? 'Verified' : 'Disconnected'}</span>
              </div>
              <div className="flex items-center gap-2">
                {asset.fault_state === 'none' ? (
                  <CheckCircle2 className="w-3.5 h-3.5 text-[#15803D]" />
                ) : (
                  <XCircle className="w-3.5 h-3.5 text-[#DC2626]" />
                )}
                <span>Actuator Fault Status: {asset.fault_state === 'none' ? 'Clear' : asset.fault_state}</span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle2 className="w-3.5 h-3.5 text-[#15803D]" />
                <span>Audit &amp; Feedback Guard Active</span>
              </div>
            </div>
          </div>

          <div className="bg-[#EFF5FB] border border-[#BFDBFE] rounded-md p-2.5 text-xs text-[#1E4D7B]">
            <p className="font-semibold flex items-center gap-1.5">
              <Info className="w-3.5 h-3.5" /> Operational Safeguard
            </p>
            <p className="text-[11px] text-[#334155] mt-0.5">
              Operator confirmation required before executing valve state change. Audit logged automatically.
            </p>
          </div>

          {feedback && (
            <div
              className={`p-2 rounded text-xs border ${
                feedback.type === 'ok'
                  ? 'bg-[#DCFCE7] border-[#BBF7D0] text-[#15803D]'
                  : 'bg-[#FEE2E2] border-[#FECACA] text-[#B91C1C]'
              }`}
            >
              {feedback.msg}
            </div>
          )}
        </div>

        <ConfirmCommandModal
          open={!!previewData}
          title="Confirm Motorised Valve Operation"
          targetAsset={previewData?.targetAsset || ''}
          requestedAction={previewData?.action || ''}
          safetySummary={previewData?.safetyChecks}
          warnings={previewData?.warnings}
          submitting={busy}
          onCancel={() => setPreviewData(null)}
          onConfirm={confirmValveOperation}
        />
      </div>
    );
  }

  return (
    <div className="neer-card p-4 flex flex-col justify-between gap-3 h-full">
      <div className="space-y-3">
        <div className="flex items-center justify-between border-b border-[#EDF2F7] pb-2.5">
          <h3 className="text-sm font-bold text-[#0F2942] capitalize truncate">
            {kind}: {asset.name || asset.code}
          </h3>
          <StatusBadge
            status={asset.sensor_status || asset.connectivity_status || asset.operational_status || asset.health_status || 'online'}
          />
        </div>
        <div className="text-xs space-y-1.5">
          {Object.entries(asset)
            .filter(([k]) => !['boundary_geojson', 'coordinates_geojson', 'pumps'].includes(k))
            .slice(0, 8)
            .map(([k, v]) => (
              <div key={k} className="flex justify-between gap-2">
                <span className="text-[#5B6F84] capitalize">{k.replace(/_/g, ' ')}</span>
                <span className="font-medium text-right text-[#0F2942] truncate max-w-[160px]">
                  {v === null || v === undefined ? 'Unavailable' : String(v)}
                </span>
              </div>
            ))}
        </div>
      </div>
      <div className="pt-2 border-t border-[#EDF2F7] flex gap-2">
        <button
          type="button"
          onClick={() =>
            navigate(
              kind === 'tank'
                ? '/tanks'
                : kind === 'pipeline'
                ? '/pipelines'
                : kind === 'pump'
                ? '/tanks'
                : '/network-map'
            )
          }
          className="neer-btn-primary w-full text-xs"
        >
          Open {kind} Workspace
        </button>
      </div>
    </div>
  );
};
