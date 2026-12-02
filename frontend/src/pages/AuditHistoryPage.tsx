import React, { useCallback, useEffect, useState } from 'react';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../hooks/useAuth';
import { api } from '../services/api';

export const AuditHistoryPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const [logs, setLogs] = useState<any[]>([]);
  const [category, setCategory] = useState('');
  const [search, setSearch] = useState('');

  const allowed = hasPermission('audit.read');

  const load = useCallback(async () => {
    if (!allowed) return;
    const p = new URLSearchParams();
    if (category) p.set('category', category);
    if (search.trim()) p.set('search', search.trim());
    const res = await api.get<any[]>(`/audit-logs${p.toString() ? `?${p.toString()}` : ''}`);
    setLogs(res);
  }, [allowed, category, search]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  if (!allowed) {
    return (
      <StateBanner
        variant="permission_denied"
        title="Audit Access Restricted"
        description="Your role does not have permission to inspect immutable operational audit records."
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-[#0F2942]">Immutable Audit History</h1>
          <p className="text-xs text-[#5B6F84]">Append-only operational trail for valve, motor, rerouting, schedule, and administrative actions.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="neer-input w-44 text-xs">
            <option value="">All Categories</option>
            <option value="valve_operation">Valve Operations</option>
            <option value="motor_operation">Motor Operations</option>
            <option value="rerouting">Rerouting</option>
            <option value="schedule_change">Schedule Changes</option>
            <option value="pressure_target">Pressure Targets</option>
            <option value="device_event">Device Events</option>
            <option value="user_action">User Actions</option>
          </select>
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search asset, user, action..."
            className="neer-input w-48 text-xs"
          />
        </div>
      </div>

      <div className="neer-card p-4 overflow-x-auto">
        {logs.length === 0 ? (
          <p className="text-xs text-[#5B6F84] py-6 text-center">No audit records match your search criteria.</p>
        ) : (
          <table className="w-full text-xs">
            <thead className="border-b border-[#DCE4EE] text-[#5B6F84]">
              <tr>
                <th className="text-left py-2">Time (IST)</th>
                <th className="text-left py-2">Operator</th>
                <th className="text-left py-2">Category</th>
                <th className="text-left py-2">Action</th>
                <th className="text-left py-2">Asset</th>
                <th className="text-left py-2">Command</th>
                <th className="text-left py-2">Outcome</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDF2F7]">
              {logs.map((a) => (
                <tr key={a.id}>
                  <td className="py-2 whitespace-nowrap">{new Date(a.recorded_at_ist).toLocaleString('en-IN')}</td>
                  <td className="py-2 font-medium">{a.username}</td>
                  <td className="py-2 capitalize">{a.category.replace(/_/g, ' ')}</td>
                  <td className="py-2 font-semibold">{a.action}</td>
                  <td className="py-2">{a.asset_label || '—'}</td>
                  <td className="py-2 font-mono">{a.command_uid || '—'}</td>
                  <td className="py-2"><StatusBadge status={a.outcome} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
};
