import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Lock, ShieldCheck, User } from 'lucide-react';
import { NeertrixLogo } from '../components/NeertrixLogo';
import { useAuth } from '../hooks/useAuth';

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(username.trim(), password);
      navigate('/', { replace: true });
    } catch (err: any) {
      setError(err.message || 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F3F6FA] flex items-center justify-center p-4">
      <div className="neer-card max-w-md w-full p-6 sm:p-8 space-y-6">
        <div className="flex items-center gap-3">
          <NeertrixLogo size="lg" />
          <div>
            <h1 className="text-xl font-bold text-[#0F2942]">NEERTRIX</h1>
            <p className="text-xs text-[#5B6F84]">Intelligent Water Distribution &amp; Network Control</p>
          </div>
        </div>

        <div className="bg-[#EFF5FB] border border-[#BFDBFE] rounded-md p-3 text-xs text-[#1E4D7B] flex items-start gap-2">
          <ShieldCheck className="w-4 h-4 shrink-0 mt-0.5" />
          <span>
            Operational Deployment: <strong>Shanthi Nagar, Palayamkottai, Tirunelveli</strong> (IST / Asia/Kolkata). Authorised personnel only.
          </span>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="login-username" className="block text-xs font-semibold text-[#0F2942] mb-1">
              Operator Username
            </label>
            <div className="relative">
              <User className="w-4 h-4 text-[#5B6F84] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="login-username"
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Enter username"
                className="neer-input pl-9"
              />
            </div>
          </div>

          <div>
            <label htmlFor="login-password" className="block text-xs font-semibold text-[#0F2942] mb-1">
              Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-[#5B6F84] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="login-password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter password"
                className="neer-input pl-9"
              />
            </div>
          </div>

          {error && (
            <div className="p-2.5 rounded bg-[#FEF2F2] border border-[#FECACA] text-xs text-[#B91C1C]">
              {error}
            </div>
          )}

          <button type="submit" disabled={submitting} className="neer-btn-primary w-full py-2.5">
            {submitting ? 'Signing in...' : 'Sign In to Control Platform'}
          </button>
        </form>
      </div>
    </div>
  );
};
