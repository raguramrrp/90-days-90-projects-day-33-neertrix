import React, { useEffect, useState } from 'react';
import { PlotlyChart } from '../components/PlotlyChart';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export const PipelineMonitoringPage: React.FC = () => {
  const [pipelines, setPipelines] = useState<any[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<any[]>('/pipelines')
      .then((res) => {
        setPipelines(res);
        if (res.length > 0) setSelectedId(res[0].id);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    api
      .get<{ history: any[] }>(`/pipelines/${selectedId}/metrics`)
      .then((res) => setHistory(res.history))
      .catch(() => setHistory([]));
  }, [selectedId]);

  if (loading) return <div className="neer-card p-6 text-sm text-[#5B6F84]">Loading pipeline telemetry...</div>;
  if (error) return <StateBanner variant="error" title="Pipeline Error" description={error} />;

  const pressurePts = history.filter((h) => h.metric_type === 'pressure');
  const flowPts = history.filter((h) => h.metric_type === 'flow');

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-[#0F2942]">Pipeline &amp; Water-Flow Monitoring</h1>
        <p className="text-xs text-[#5B6F84]">
          Registered segments, flow velocity, pressure bounds, estimated loss, and sensor health diagnostics.
        </p>
      </div>

      {pipelines.length === 0 ? (
        <StateBanner
          variant="empty"
          title="No Pipelines Registered"
          description="Add verified main and branch pipeline segments in Administration → Network & Geo Setup."
        />
      ) : (
        <>
          <div className="neer-card overflow-x-auto">
            <table className="w-full text-xs">
              <thead className="bg-[#F8FAFC] border-b border-[#DCE4EE] text-[#5B6F84]">
                <tr>
                  <th className="text-left px-4 py-2.5">Segment</th>
                  <th className="text-left px-4 py-2.5">Role</th>
                  <th className="text-left px-4 py-2.5">Spec</th>
                  <th className="text-left px-4 py-2.5">Incoming / Outgoing Flow</th>
                  <th className="text-left px-4 py-2.5">Velocity</th>
                  <th className="text-left px-4 py-2.5">Pressure (Range)</th>
                  <th className="text-left px-4 py-2.5">Est. Loss</th>
                  <th className="text-left px-4 py-2.5">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EDF2F7]">
                {pipelines.map((p) => (
                  <tr
                    key={p.id}
                    onClick={() => setSelectedId(p.id)}
                    className={`cursor-pointer hover:bg-[#F8FAFC] ${selectedId === p.id ? 'bg-[#EFF5FB]/60' : ''}`}
                  >
                    <td className="px-4 py-2.5 font-semibold text-[#0F2942]">
                      {p.name} <span className="text-[#5B6F84] font-normal">({p.segment_code})</span>
                    </td>
                    <td className="px-4 py-2.5 capitalize">{p.pipeline_role}</td>
                    <td className="px-4 py-2.5">
                      {p.length_meters}m · Ø{p.diameter_mm}mm {p.material || ''}
                    </td>
                    <td className="px-4 py-2.5">
                      {p.incoming_flow_lpm ?? 'Unavailable'} / {p.outgoing_flow_lpm ?? 'Unavailable'} L/min
                    </td>
                    <td className="px-4 py-2.5">{p.flow_velocity_mps !== null ? `${p.flow_velocity_mps} m/s` : 'Unavailable'}</td>
                    <td className="px-4 py-2.5">
                      {p.current_pressure_bar !== null ? `${p.current_pressure_bar} bar` : 'Unavailable'}{' '}
                      <span className="text-[#5B6F84]">({p.min_pressure_bar}–{p.max_pressure_bar})</span>
                    </td>
                    <td className="px-4 py-2.5">
                      {p.estimated_loss_lpm !== null ? `${p.estimated_loss_lpm} L/min` : 'Insufficient sensors'}
                    </td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={p.operational_status} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="neer-card p-4">
              <h2 className="text-sm font-bold text-[#0F2942] mb-2">Historical Pressure (Selected Segment)</h2>
              {pressurePts.length === 0 ? (
                <p className="text-xs text-[#5B6F84] py-8 text-center">No pressure measurements recorded for this segment.</p>
              ) : (
                <PlotlyChart
                  data={[{ x: pressurePts.map((p) => p.recorded_at_ist), y: pressurePts.map((p) => p.value), type: 'scatter', mode: 'lines+markers', line: { color: '#1E4D7B' } }]}
                  layout={{ yaxis: { title: 'Pressure (bar)' } }}
                />
              )}
            </div>
            <div className="neer-card p-4">
              <h2 className="text-sm font-bold text-[#0F2942] mb-2">Historical Flow (Selected Segment)</h2>
              {flowPts.length === 0 ? (
                <p className="text-xs text-[#5B6F84] py-8 text-center">No flow measurements recorded for this segment.</p>
              ) : (
                <PlotlyChart
                  data={[{ x: flowPts.map((p) => p.recorded_at_ist), y: flowPts.map((p) => p.value), type: 'scatter', mode: 'lines+markers', line: { color: '#0F8A9C' } }]}
                  layout={{ yaxis: { title: 'Flow (L/min)' } }}
                />
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
