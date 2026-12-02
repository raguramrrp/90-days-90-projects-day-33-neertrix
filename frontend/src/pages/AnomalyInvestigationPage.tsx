import React, { useCallback, useEffect, useState } from 'react';
import { ScanSearch } from 'lucide-react';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export const AnomalyInvestigationPage: React.FC = () => {
  const [anomalies, setAnomalies] = useState<any[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const [scanning, setScanning] = useState(false);

  const load = useCallback(() => {
    api.get<any[]>('/anomalies').then(setAnomalies).catch((e) => setMsg(e.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const runScan = async () => {
    setScanning(true);
    setMsg(null);
    try {
      const res = await api.post<any>('/anomalies/scan');
      setMsg(`Scan completed across ${res.scanned_sensors} sensors, ${res.scanned_tanks} tanks, and ${res.scanned_meters} meters. New detections: ${res.anomalies_created.length}.`);
      load();
    } catch (err: any) {
      setMsg(err.message);
    } finally {
      setScanning(false);
    }
  };

  const updateStatus = async (id: number, statusValue: string) => {
    await api.patch(`/anomalies/${id}?status_value=${statusValue}`);
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-[#0F2942]">Anomaly Investigation</h1>
          <p className="text-xs text-[#5B6F84]">
            Explainable statistical and pattern-based detection over recorded pressure, flow, tank, and meter telemetry.
          </p>
        </div>
        <button type="button" disabled={scanning} onClick={runScan} className="neer-btn-primary text-xs">
          <ScanSearch className="w-3.5 h-3.5" /> {scanning ? 'Analyzing Telemetry...' : 'Run Anomaly Scan'}
        </button>
      </div>

      {msg && <StateBanner variant="empty" title="Telemetry Analysis" description={msg} />}

      {anomalies.length === 0 ? (
        <StateBanner
          variant="empty"
          title="No Anomalies Detected"
          description="No abnormal pressure, flow, leakage suspicion, or meter anomalies have been flagged in recorded telemetry."
        />
      ) : (
        <div className="space-y-3">
          {anomalies.map((a) => (
            <div key={a.id} className="neer-card p-4 space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold text-[#0F2942]">{a.anomaly_code}</span>
                  <StatusBadge status={a.severity} />
                  <StatusBadge status={a.status} />
                </div>
                <span className="text-xs text-[#5B6F84]">{new Date(a.detected_at_ist).toLocaleString('en-IN')}</span>
              </div>
              <p className="text-sm font-semibold text-[#0F2942]">
                {a.anomaly_type.replace(/_/g, ' ').toUpperCase()} — {a.asset_label}
              </p>
              <p className="text-xs text-[#334155]">{a.explanation}</p>
              <div className="text-[11px] bg-[#F8FAFC] border border-[#EDF2F7] rounded p-2 font-mono text-[#475569]">
                Evidence: {JSON.stringify(a.evidence)}
              </div>
              <div className="flex flex-wrap gap-2 pt-1">
                {['investigating', 'confirmed', 'resolved', 'dismissed'].map((st) => (
                  <button
                    key={st}
                    type="button"
                    onClick={() => updateStatus(a.id, st)}
                    className="neer-btn-secondary text-[11px] py-1 px-2.5 capitalize"
                  >
                    Mark {st}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
