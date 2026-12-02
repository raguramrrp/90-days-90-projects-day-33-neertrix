import React, { useCallback, useEffect, useState } from 'react';
import { GitFork, Play, RotateCcw } from 'lucide-react';
import { ConfirmCommandModal } from '../components/ConfirmCommandModal';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export const WaterReroutingPage: React.FC = () => {
  const [tanks, setTanks] = useState<any[]>([]);
  const [zones, setZones] = useState<any[]>([]);
  const [routes, setRoutes] = useState<any[]>([]);
  const [sourceTankId, setSourceTankId] = useState<number>(0);
  const [destZoneId, setDestZoneId] = useState<number>(0);
  const [targetFlow, setTargetFlow] = useState<number>(150);
  const [routeName, setRouteName] = useState('');
  const [routeMode, setRouteMode] = useState('temporary');
  const [analysis, setAnalysis] = useState<any | null>(null);
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [confirmRoute, setConfirmRoute] = useState<any | null>(null);

  const load = useCallback(async () => {
    try {
      const [t, z, r] = await Promise.all([
        api.get<any[]>('/tanks'),
        api.get<any[]>('/geography/zones'),
        api.get<any[]>('/rerouting/routes'),
      ]);
      setTanks(t);
      setZones(z);
      setRoutes(r);
      if (t.length && !sourceTankId) setSourceTankId(t[0].id);
      if (z.length && !destZoneId) setDestZoneId(z[0].id);
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const runAnalysis = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      const res = await api.post<any>('/rerouting/analyze', {
        source_tank_id: sourceTankId,
        destination_zone_id: destZoneId,
        target_flow_lpm: targetFlow,
      });
      setAnalysis(res);
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  const saveRoute = async () => {
    if (!analysis?.feasible) return;
    try {
      await api.post('/rerouting/routes', {
        route_code: `RT-${Date.now().toString().slice(-5)}`,
        name: routeName || `${analysis.source_tank.name} -> ${analysis.destination_zone.name}`,
        source_tank_id: sourceTankId,
        destination_zone_id: destZoneId,
        pipeline_ids: analysis.pipelines.map((p: any) => p.id),
        valve_sequence: analysis.recommended_valve_sequence,
        target_flow_max_lpm: targetFlow,
        route_mode: routeMode,
      });
      setMsg({ type: 'ok', text: 'Route configuration saved and ready for preview/execution.' });
      setRouteName('');
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  const executeConfirmedRoute = async () => {
    if (!confirmRoute) return;
    try {
      const res = await api.post<any>(`/rerouting/routes/${confirmRoute.id}/execute?confirm=true`);
      setMsg({ type: 'ok', text: `Rerouting executed across ${res.executed_commands?.length || 0} valve step(s).` });
      setConfirmRoute(null);
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
      setConfirmRoute(null);
    }
  };

  const restoreRoute = async (id: number) => {
    try {
      await api.post(`/rerouting/routes/${id}/restore`);
      setMsg({ type: 'ok', text: 'Route marked restored.' });
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-[#0F2942]">Intelligent Water Rerouting</h1>
        <p className="text-xs text-[#5B6F84]">
          Graph-based network path analysis, capacity &amp; pressure verification, gradual valve staging, and safe route restoration.
        </p>
      </div>

      {msg && (
        <StateBanner variant={msg.type === 'ok' ? 'empty' : 'error'} title="Rerouting Update" description={msg.text} />
      )}

      {tanks.length === 0 || zones.length === 0 ? (
        <StateBanner
          variant="empty"
          title="Insufficient Network Topology"
          description="Register at least one source tank, distribution zone, pipeline segment, and valve to analyze water rerouting."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <form onSubmit={runAnalysis} className="neer-card p-4 lg:col-span-5 space-y-3">
            <h2 className="text-sm font-bold text-[#0F2942] flex items-center gap-2">
              <GitFork className="w-4 h-4 text-[#1E4D7B]" /> Analyze Feasible Route
            </h2>
            <div>
              <label className="block text-xs font-medium mb-1">Source Tank</label>
              <select value={sourceTankId} onChange={(e) => setSourceTankId(Number(e.target.value))} className="neer-input">
                {tanks.map((t) => (
                  <option key={t.id} value={t.id}>{t.name} ({t.tank_code})</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Destination Zone</label>
              <select value={destZoneId} onChange={(e) => setDestZoneId(Number(e.target.value))} className="neer-input">
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>{z.name} ({z.code})</option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-medium mb-1">Target Flow (L/min)</label>
                <input type="number" min={10} value={targetFlow} onChange={(e) => setTargetFlow(Number(e.target.value))} className="neer-input" />
              </div>
              <div>
                <label className="block text-xs font-medium mb-1">Route Mode</label>
                <select value={routeMode} onChange={(e) => setRouteMode(e.target.value)} className="neer-input">
                  <option value="temporary">Temporary</option>
                  <option value="permanent">Permanent</option>
                  <option value="scheduled">Scheduled</option>
                  <option value="emergency">Emergency</option>
                </select>
              </div>
            </div>
            <div>
              <label className="block text-xs font-medium mb-1">Optional Route Name</label>
              <input type="text" value={routeName} onChange={(e) => setRouteName(e.target.value)} placeholder="e.g. Bypass South via Extension" className="neer-input" />
            </div>
            <button type="submit" className="neer-btn-primary w-full">Analyze Route &amp; Safety</button>
          </form>

          <div className="neer-card p-4 lg:col-span-7 space-y-3">
            <h2 className="text-sm font-bold text-[#0F2942]">Route Feasibility &amp; Valve Sequence Preview</h2>
            {!analysis ? (
              <p className="text-xs text-[#5B6F84] py-6">Select a source tank and destination zone and click Analyze Route &amp; Safety.</p>
            ) : (
              <div className="space-y-3 text-xs">
                <div className={`p-3 rounded border ${analysis.feasible ? 'bg-[#DCFCE7] border-[#BBF7D0] text-[#15803D]' : 'bg-[#FEE2E2] border-[#FECACA] text-[#B91C1C]'}`}>
                  <p className="font-bold">{analysis.feasible ? 'FEASIBLE ROUTE VERIFIED' : 'ROUTE BLOCKED'}</p>
                  <p className="mt-0.5">{analysis.expected_effect}</p>
                </div>

                {analysis.blocking_reasons?.length > 0 && (
                  <ul className="list-disc pl-5 text-[#B91C1C] space-y-1">
                    {analysis.blocking_reasons.map((b: string, i: number) => <li key={i}>{b}</li>)}
                  </ul>
                )}
                {analysis.warnings?.length > 0 && (
                  <ul className="list-disc pl-5 text-[#B45309] space-y-1">
                    {analysis.warnings.map((w: string, i: number) => <li key={i}>{w}</li>)}
                  </ul>
                )}

                <div className="grid grid-cols-2 gap-3 bg-[#F8FAFC] p-3 rounded border border-[#EDF2F7]">
                  <div>
                    <div className="text-[#5B6F84]">Pipeline Segments</div>
                    <div className="font-semibold">{analysis.pipelines.map((p: any) => p.segment_code).join(' → ') || 'None'}</div>
                  </div>
                  <div>
                    <div className="text-[#5B6F84]">Bottleneck Capacity</div>
                    <div className="font-semibold">{analysis.bottleneck_capacity_lpm} L/min</div>
                  </div>
                </div>

                <div>
                  <div className="font-semibold text-[#0F2942] mb-1">Controlled Valve Sequence ({analysis.recommended_valve_sequence.length} steps)</div>
                  <div className="space-y-1">
                    {analysis.recommended_valve_sequence.map((st: any, idx: number) => (
                      <div key={idx} className="px-2.5 py-1.5 bg-[#F8FAFC] border border-[#EDF2F7] rounded flex justify-between">
                        <span>Step {idx + 1}: {st.valve_code}</span>
                        <span className="font-semibold uppercase">{st.action} ({st.position_pct}%)</span>
                      </div>
                    ))}
                  </div>
                </div>

                {analysis.feasible && (
                  <button type="button" onClick={saveRoute} className="neer-btn-primary">
                    Save Verified Route Configuration
                  </button>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Saved Routes */}
      <div className="neer-card p-4">
        <h2 className="text-sm font-bold text-[#0F2942] mb-3">Configured Rerouting Plans</h2>
        {routes.length === 0 ? (
          <p className="text-xs text-[#5B6F84]">No rerouting plans saved.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="border-b border-[#DCE4EE] text-[#5B6F84]">
                <tr>
                  <th className="text-left py-2">Code</th>
                  <th className="text-left py-2">Route Name</th>
                  <th className="text-left py-2">Mode</th>
                  <th className="text-left py-2">Status</th>
                  <th className="text-left py-2">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EDF2F7]">
                {routes.map((r) => (
                  <tr key={r.id}>
                    <td className="py-2 font-mono">{r.route_code}</td>
                    <td className="py-2 font-semibold">{r.name}</td>
                    <td className="py-2 capitalize">{r.route_mode}</td>
                    <td className="py-2"><StatusBadge status={r.status} /></td>
                    <td className="py-2 flex gap-2">
                      <button type="button" onClick={() => setConfirmRoute(r)} className="neer-btn-primary text-[11px] py-1 px-2">
                        <Play className="w-3 h-3" /> Execute
                      </button>
                      <button type="button" onClick={() => restoreRoute(r.id)} className="neer-btn-secondary text-[11px] py-1 px-2">
                        <RotateCcw className="w-3 h-3" /> Restore
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <ConfirmCommandModal
        open={!!confirmRoute}
        title="Confirm Rerouting Execution"
        targetAsset={confirmRoute?.name || ''}
        requestedAction={`Execute ${confirmRoute?.valve_sequence?.length || 0}-step gradual valve transition`}
        onCancel={() => setConfirmRoute(null)}
        onConfirm={executeConfirmedRoute}
      />
    </div>
  );
};
