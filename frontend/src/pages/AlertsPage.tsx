import React, { useCallback, useEffect, useState } from 'react';
import { Check, CheckCheck } from 'lucide-react';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export const AlertsPage: React.FC = () => {
  const [alerts, setAlerts] = useState<any[]>([]);
  const [filter, setFilter] = useState('');

  const load = useCallback(() => {
    api.get<any[]>(`/alerts${filter ? `?resolution_status=${filter}` : ''}`).then(setAlerts).catch(() => {});
  }, [filter]);

  useEffect(() => {
    load();
  }, [load]);

  const ack = async (id: number) => {
    await api.post(`/alerts/${id}/acknowledge`);
    load();
  };

  const resolve = async (id: number) => {
    await api.post(`/alerts/${id}/resolve`);
    load();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-[#0F2942]">Alerts &amp; Escalations</h1>
          <p className="text-xs text-[#5B6F84]">Tank, motor, pressure, leak suspicion, sensor connectivity, and command failure alerts.</p>
        </div>
        <select value={filter} onChange={(e) => setFilter(e.target.value)} className="neer-input w-44 text-xs">
          <option value="">All Alerts</option>
          <option value="open">Open</option>
          <option value="in_progress">In Progress</option>
          <option value="resolved">Resolved</option>
        </select>
      </div>

      {alerts.length === 0 ? (
        <StateBanner variant="empty" title="No Active Alerts" description="No operational alerts match the selected filter." />
      ) : (
        <div className="neer-card overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-[#F8FAFC] border-b border-[#DCE4EE] text-[#5B6F84]">
              <tr>
                <th className="text-left px-4 py-2.5">Alert</th>
                <th className="text-left px-4 py-2.5">Asset</th>
                <th className="text-left px-4 py-2.5">Severity</th>
                <th className="text-left px-4 py-2.5">Ack / Status</th>
                <th className="text-left px-4 py-2.5">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDF2F7]">
              {alerts.map((a) => (
                <tr key={a.id}>
                  <td className="px-4 py-2.5">
                    <div className="font-semibold text-[#0F2942]">{a.title}</div>
                    <div className="text-[#5B6F84]">{a.description}</div>
                  </td>
                  <td className="px-4 py-2.5">{a.asset_label || 'System'}</td>
                  <td className="px-4 py-2.5"><StatusBadge status={a.severity} /></td>
                  <td className="px-4 py-2.5">
                    <StatusBadge status={a.resolution_status} /> <span className="ml-1 text-[#5B6F84]">({a.acknowledgement_status})</span>
                  </td>
                  <td className="px-4 py-2.5 flex gap-1.5">
                    {a.acknowledgement_status === 'unacknowledged' && (
                      <button type="button" onClick={() => ack(a.id)} className="neer-btn-secondary text-[11px] py-1 px-2">
                        <Check className="w-3 h-3" /> Acknowledge
                      </button>
                    )}
                    {a.resolution_status !== 'resolved' && (
                      <button type="button" onClick={() => resolve(a.id)} className="neer-btn-primary text-[11px] py-1 px-2">
                        <CheckCheck className="w-3 h-3" /> Resolve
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
  );
};
