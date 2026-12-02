import React, { useCallback, useEffect, useState } from 'react';
import { Search } from 'lucide-react';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { api } from '../services/api';

export const ComplaintsPage: React.FC = () => {
  const [complaints, setComplaints] = useState<any[]>([]);
  const [summary, setSummary] = useState<any | null>(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const load = useCallback(async () => {
    const p = new URLSearchParams();
    if (statusFilter) p.set('status', statusFilter);
    if (priorityFilter) p.set('priority', priorityFilter);
    const q = p.toString() ? `?${p.toString()}` : '';
    const [list, sum] = await Promise.all([
      api.get<any[]>(`/complaints${q}`),
      api.get<any>('/complaints/summary'),
    ]);
    setComplaints(list);
    setSummary(sum);
  }, [statusFilter, priorityFilter]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  const updateStatus = async (id: number, status: string) => {
    setMsg(null);
    try {
      const payload: any = { status };
      if (status === 'rejected') {
        const reason = window.prompt('Enter rejection reason:');
        if (!reason) return;
        payload.rejection_reason = reason;
      } else if (status === 'resolved') {
        const notes = window.prompt('Optional resolution notes:') || 'Resolved by control room team.';
        payload.resolution_notes = notes;
      }
      await api.patch(`/complaints/${id}`, payload);
      setMsg({ type: 'ok', text: `Complaint status updated to ${status.replace(/_/g, ' ').toUpperCase()}.` });
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  const filtered = complaints.filter((c) => {
    if (!searchTerm.trim()) return true;
    const q = searchTerm.toLowerCase();
    return (
      c.complaint_number.toLowerCase().includes(q) ||
      c.area_name.toLowerCase().includes(q) ||
      c.street_name.toLowerCase().includes(q) ||
      c.description.toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold text-[#0F2942]">Complaints Review &amp; Dispatch</h1>
          <p className="text-xs text-[#5B6F84]">
            Monitor incoming water service complaints linked to distribution zones and street pipelines, and track field resolution.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[#5B6F84] absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search ID, street, issue..."
              className="neer-input pl-8 w-48 text-xs"
            />
          </div>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="neer-input w-40 text-xs">
            <option value="">All Statuses</option>
            <option value="received">Received</option>
            <option value="under_review">Under Review</option>
            <option value="assigned">Assigned</option>
            <option value="in_progress">In Progress</option>
            <option value="resolved">Resolved</option>
            <option value="reopened">Reopened</option>
            <option value="rejected">Rejected</option>
          </select>
          <select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)} className="neer-input w-36 text-xs">
            <option value="">All Priorities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>
      </div>

      {msg && <StateBanner variant={msg.type === 'ok' ? 'empty' : 'error'} title="Complaint Update" description={msg.text} />}

      {summary && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          <div className="neer-card p-3.5"><div className="text-xs text-[#5B6F84]">Total Logged</div><div className="text-lg font-bold">{summary.total_complaints}</div></div>
          <div className="neer-card p-3.5"><div className="text-xs text-[#5B6F84]">Open Complaints</div><div className="text-lg font-bold">{summary.open_complaints}</div></div>
          <div className="neer-card p-3.5"><div className="text-xs text-[#5B6F84]">High Priority Open</div><div className="text-lg font-bold text-[#DC2626]">{summary.high_priority_complaints}</div></div>
          <div className="neer-card p-3.5"><div className="text-xs text-[#5B6F84]">Avg Resolution Time</div><div className="text-lg font-bold">{summary.avg_resolution_hours !== null ? `${summary.avg_resolution_hours}h` : 'Unavailable'}</div></div>
        </div>
      )}

      <div className="neer-card p-4 overflow-x-auto">
        <h2 className="text-sm font-bold text-[#0F2942] mb-3">Recorded Water Complaints ({filtered.length})</h2>
        {filtered.length === 0 ? (
          <p className="text-xs text-[#5B6F84] py-8 text-center">No complaints match the selected filters.</p>
        ) : (
          <table className="w-full text-xs">
            <thead className="border-b border-[#DCE4EE] text-[#5B6F84]">
              <tr>
                <th className="text-left py-2 pr-3">Complaint ID</th>
                <th className="text-left py-2 pr-3">Submitted (IST)</th>
                <th className="text-left py-2 pr-3">Area &amp; Street</th>
                <th className="text-left py-2 pr-3">Category</th>
                <th className="text-left py-2 pr-3">Description</th>
                <th className="text-left py-2 pr-3">Priority</th>
                <th className="text-left py-2 pr-3">Status</th>
                <th className="text-left py-2">Operator Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDF2F7]">
              {filtered.map((c) => (
                <tr key={c.id}>
                  <td className="py-2.5 pr-3 font-semibold whitespace-nowrap">{c.complaint_number}</td>
                  <td className="py-2.5 pr-3 whitespace-nowrap text-[#5B6F84]">
                    {new Date(c.submitted_at_ist).toLocaleString('en-IN')}
                  </td>
                  <td className="py-2.5 pr-3">
                    <div className="font-medium text-[#0F2942]">{c.area_name}</div>
                    <div className="text-[#5B6F84]">{c.street_name}</div>
                  </td>
                  <td className="py-2.5 pr-3 capitalize">{c.category.replace(/_/g, ' ')}</td>
                  <td className="py-2.5 pr-3 max-w-xs text-[#334155]">
                    <div>{c.description}</div>
                    {c.resolution_notes && (
                      <div className="text-[11px] text-[#15803D] mt-0.5">Note: {c.resolution_notes}</div>
                    )}
                  </td>
                  <td className="py-2.5 pr-3"><StatusBadge status={c.priority} /></td>
                  <td className="py-2.5 pr-3"><StatusBadge status={c.status} /></td>
                  <td className="py-2.5">
                    <select
                      value={c.status}
                      onChange={(e) => updateStatus(c.id, e.target.value)}
                      aria-label={`Update status for ${c.complaint_number}`}
                      className="neer-input py-1 text-[11px] w-32"
                    >
                      <option value="received">Received</option>
                      <option value="under_review">Under Review</option>
                      <option value="assigned">Assigned</option>
                      <option value="in_progress">In Progress</option>
                      <option value="resolved">Resolved</option>
                      <option value="reopened">Reopened</option>
                      <option value="rejected">Rejected</option>
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
};
