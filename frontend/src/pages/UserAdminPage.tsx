import React, { useCallback, useEffect, useState } from 'react';
import { UserPlus } from 'lucide-react';
import { StateBanner } from '../components/StateBanner';
import { StatusBadge } from '../components/StatusBadge';
import { useAuth } from '../hooks/useAuth';
import { api } from '../services/api';

export const UserAdminPage: React.FC = () => {
  const { hasPermission } = useAuth();
  const [users, setUsers] = useState<any[]>([]);
  const [roles, setRoles] = useState<any[]>([]);
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [roleSlug, setRoleSlug] = useState('control_room_operator');
  const [msg, setMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const allowed = hasPermission('users.manage');

  const load = useCallback(async () => {
    if (!allowed) return;
    const [u, r] = await Promise.all([api.get<any[]>('/users'), api.get<any[]>('/roles')]);
    setUsers(u);
    setRoles(r);
  }, [allowed]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  if (!allowed) {
    return (
      <StateBanner
        variant="permission_denied"
        title="Administrator Permission Required"
        description="User and role administration requires System Administrator privileges."
      />
    );
  }

  const createUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await api.post('/users', {
        username,
        email,
        full_name: fullName,
        password,
        role_slugs: [roleSlug],
      });
      setUsername('');
      setEmail('');
      setFullName('');
      setPassword('');
      setMsg({ type: 'ok', text: 'User account created.' });
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  const toggleActive = async (u: any) => {
    try {
      await api.patch(`/users/${u.id}`, { is_active: !u.is_active });
      load();
    } catch (err: any) {
      setMsg({ type: 'err', text: err.message });
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-[#0F2942]">User Administration &amp; RBAC</h1>
        <p className="text-xs text-[#5B6F84]">Manage operator accounts and role-based access permissions.</p>
      </div>

      {msg && <StateBanner variant={msg.type === 'ok' ? 'empty' : 'error'} title="User Update" description={msg.text} />}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <form onSubmit={createUser} className="neer-card p-4 lg:col-span-4 space-y-3">
          <h2 className="text-sm font-bold text-[#0F2942] flex items-center gap-2"><UserPlus className="w-4 h-4 text-[#1E4D7B]" /> Create Operator Account</h2>
          <div>
            <label className="block text-xs font-medium mb-1">Username</label>
            <input type="text" required value={username} onChange={(e) => setUsername(e.target.value)} className="neer-input" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Full Name</label>
            <input type="text" required value={fullName} onChange={(e) => setFullName(e.target.value)} className="neer-input" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Email</label>
            <input type="email" required value={email} onChange={(e) => setEmail(e.target.value)} className="neer-input" />
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Role</label>
            <select value={roleSlug} onChange={(e) => setRoleSlug(e.target.value)} className="neer-input">
              {roles.map((r) => <option key={r.slug} value={r.slug}>{r.name}</option>)}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium mb-1">Initial Password (min 8 chars)</label>
            <input type="password" required minLength={8} value={password} onChange={(e) => setPassword(e.target.value)} className="neer-input" />
          </div>
          <button type="submit" className="neer-btn-primary w-full">Create User</button>
        </form>

        <div className="neer-card p-4 lg:col-span-8 overflow-x-auto">
          <h2 className="text-sm font-bold text-[#0F2942] mb-3">Registered Users ({users.length})</h2>
          <table className="w-full text-xs">
            <thead className="border-b border-[#DCE4EE] text-[#5B6F84]">
              <tr>
                <th className="text-left py-2">Username</th>
                <th className="text-left py-2">Name</th>
                <th className="text-left py-2">Role</th>
                <th className="text-left py-2">Status</th>
                <th className="text-left py-2">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#EDF2F7]">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="py-2 font-semibold">{u.username}</td>
                  <td className="py-2">{u.full_name}</td>
                  <td className="py-2">{u.roles.map((r: any) => r.name).join(', ')}</td>
                  <td className="py-2"><StatusBadge status={u.is_active ? 'active' : 'inactive'} /></td>
                  <td className="py-2">
                    <button type="button" onClick={() => toggleActive(u)} className="neer-btn-secondary text-[11px] py-1 px-2">
                      {u.is_active ? 'Deactivate' : 'Activate'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
