import React, { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  BarChart3,
  Bell,
  CalendarClock,
  Droplets,
  LayoutDashboard,
  LogOut,
  Map,
  Menu,
  Settings,
  Wifi,
  WifiOff,
  X,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { api } from '../services/api';
import { NeertrixLogo } from './NeertrixLogo';

interface SubTab {
  label: string;
  to: string;
}

const PRIMARY_NAV = [
  { label: 'Overview', to: '/', icon: LayoutDashboard, match: ['/'] },
  {
    label: 'Network Map',
    to: '/network-map',
    icon: Map,
    match: ['/network-map', '/tanks', '/pipelines', '/valves', '/rerouting', '/pressure'],
  },
  { label: 'Schedule', fullLabel: 'Distribution Schedule', to: '/schedules', icon: CalendarClock, match: ['/schedules'] },
  {
    label: 'Usage',
    fullLabel: 'Household Usage',
    to: '/household-usage',
    icon: Droplets,
    match: ['/household-usage', '/water-loss'],
  },
  {
    label: 'Complaints',
    to: '/complaints',
    icon: AlertTriangle,
    match: ['/complaints', '/anomalies', '/alerts'],
  },
  { label: 'Analytics', to: '/analytics', icon: BarChart3, match: ['/analytics'] },
  {
    label: 'Admin',
    fullLabel: 'Administration',
    to: '/admin/network',
    icon: Settings,
    match: ['/admin/network', '/devices', '/users', '/audit'],
  },
];

const SUB_TABS_MAP: Record<string, SubTab[]> = {
  network: [
    { label: 'Live Network Map', to: '/network-map' },
    { label: 'Tank & Motor Automation', to: '/tanks' },
    { label: 'Pipeline Monitoring', to: '/pipelines' },
    { label: 'Motorised Valve Control', to: '/valves' },
    { label: 'Water Rerouting', to: '/rerouting' },
    { label: 'Pressure Management', to: '/pressure' },
  ],
  usage: [
    { label: 'Household Usage', to: '/household-usage' },
    { label: 'Water Loss Intelligence', to: '/water-loss' },
  ],
  incidents: [
    { label: 'Public Complaints', to: '/complaints' },
    { label: 'Anomaly Investigation', to: '/anomalies' },
    { label: 'Alerts & Escalations', to: '/alerts' },
  ],
  admin: [
    { label: 'Network & Geo Setup', to: '/admin/network' },
    { label: 'Device & IoT Registry', to: '/devices' },
    { label: 'User Administration', to: '/users' },
    { label: 'Audit History', to: '/audit' },
  ],
};

function getSubTabs(pathname: string): SubTab[] {
  if (['/network-map', '/tanks', '/pipelines', '/valves', '/rerouting', '/pressure'].includes(pathname)) {
    return SUB_TABS_MAP.network;
  }
  if (['/household-usage', '/water-loss'].includes(pathname)) {
    return SUB_TABS_MAP.usage;
  }
  if (['/complaints', '/anomalies', '/alerts'].includes(pathname)) {
    return SUB_TABS_MAP.incidents;
  }
  if (['/admin/network', '/devices', '/users', '/audit'].includes(pathname)) {
    return SUB_TABS_MAP.admin;
  }
  return [];
}

export const TopNavLayout: React.FC = () => {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [istTime, setIstTime] = useState('');
  const [connStatus, setConnStatus] = useState<'connected' | 'disconnected'>('disconnected');
  const [localityLabel, setLocalityLabel] = useState('Shanthi Nagar - Palayamkottai');
  const [notifications, setNotifications] = useState<{ unread_count: number; items: any[] }>({ unread_count: 0, items: [] });
  const [showNotifications, setShowNotifications] = useState(false);
  const [showProfile, setShowProfile] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const subTabs = getSubTabs(location.pathname);

  useEffect(() => {
    const updateClock = () => {
      const now = new Date();
      const fmt = new Intl.DateTimeFormat('en-IN', {
        timeZone: 'Asia/Kolkata',
        hour: '2-digit',
        minute: '2-digit',
        day: '2-digit',
        month: 'short',
      }).format(now);
      setIstTime(fmt);
    };
    updateClock();
    const timer = setInterval(updateClock, 30_000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    let active = true;
    const loadHeaderStatus = async () => {
      try {
        const [ov, notif] = await Promise.all([
          api.get<any>('/overview'),
          api.get<{ unread_count: number; items: any[] }>('/notifications'),
        ]);
        if (!active) return;
        setConnStatus(ov.system_connection_status || 'disconnected');
        if (ov.locality?.display_label) setLocalityLabel(ov.locality.display_label);
        setNotifications(notif);
      } catch {
        // ignore transient polling failure
      }
    };
    loadHeaderStatus();
    const iv = setInterval(loadHeaderStatus, 25_000);
    return () => {
      active = false;
      clearInterval(iv);
    };
  }, [location.pathname]);

  const markRead = async (id: number) => {
    try {
      await api.post(`/notifications/${id}/read`);
      setNotifications((prev) => ({
        unread_count: Math.max(0, prev.unread_count - 1),
        items: prev.items.map((n) => (n.id === id ? { ...n, is_read: true } : n)),
      }));
    } catch {
      // ignore
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#F3F6FA]">
      {/* Primary Horizontal Top Bar */}
      <header className="bg-white border-b border-[#DCE4EE] sticky top-0 z-[1100]">
        <div className="max-w-[1600px] mx-auto px-3 sm:px-5 h-16 flex items-center justify-between gap-2">
          {/* Brand */}
          <Link to="/" className="flex items-center gap-2 shrink-0">
            <NeertrixLogo size="sm" />
            <div className="leading-tight">
              <div className="text-sm font-bold tracking-tight text-[#0F2942]">NEERTRIX</div>
              <div className="text-[10px] font-medium text-[#5B6F84] hidden 2xl:block">Smart Water. Smart City.</div>
            </div>
          </Link>

          {/* Horizontal Nav (Desktop >= 1024px, never overflows) */}
          <nav className="hidden lg:flex items-center gap-0.5 min-w-0" aria-label="Primary Navigation">
            {PRIMARY_NAV.map((item) => {
              const Icon = item.icon;
              const isActive = item.match.includes(location.pathname);
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`px-2.5 py-1.5 rounded-md text-xs font-semibold flex items-center gap-1.5 transition-colors whitespace-nowrap ${
                    isActive
                      ? 'bg-[#1E4D7B] text-white'
                      : 'text-[#0F2942] hover:bg-[#EFF5FB] hover:text-[#1E4D7B]'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5 shrink-0" />
                  <span className="2xl:hidden">{item.label}</span>
                  <span className="hidden 2xl:inline">{item.fullLabel || item.label}</span>
                </Link>
              );
            })}
          </nav>

          {/* Right Header Controls (always visible, never clipped) */}
          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
            <div
              title={localityLabel}
              className="hidden 2xl:flex items-center px-2.5 py-1 text-xs font-medium bg-[#F8FAFC] border border-[#DCE4EE] rounded-md text-[#0F2942]"
            >
              <span className="truncate max-w-[160px]">{localityLabel}</span>
            </div>

            {connStatus === 'connected' ? (
              <span className="px-2 py-1 rounded text-[11px] font-semibold bg-[#DCFCE7] text-[#15803D] border border-[#BBF7D0] flex items-center gap-1 whitespace-nowrap">
                <Wifi className="w-3 h-3" /> <span className="hidden sm:inline">CONNECTED</span>
              </span>
            ) : (
              <span className="px-2 py-1 rounded text-[11px] font-semibold bg-[#F1F5F9] text-[#475569] border border-[#CBD5E1] flex items-center gap-1 whitespace-nowrap">
                <WifiOff className="w-3 h-3" /> <span className="hidden sm:inline">DISCONNECTED</span>
              </span>
            )}

            <div className="hidden xl:block text-right leading-tight text-[11px] text-[#5B6F84] whitespace-nowrap">
              <div className="font-semibold text-[#0F2942]">{istTime}</div>
              <div>IST</div>
            </div>

            {/* Notification Centre */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setShowNotifications((v) => !v);
                  setShowProfile(false);
                }}
                aria-label="Notifications"
                className="relative p-1.5 rounded-md border border-[#DCE4EE] bg-white hover:bg-[#F3F6FA] text-[#0F2942]"
              >
                <Bell className="w-4 h-4" />
                {notifications.unread_count > 0 && (
                  <span className="absolute -top-1 -right-1 px-1.5 bg-[#DC2626] text-white text-[10px] font-bold rounded-full">
                    {notifications.unread_count}
                  </span>
                )}
              </button>
              {showNotifications && (
                <div className="absolute right-0 mt-2 w-80 bg-white border border-[#DCE4EE] rounded-lg shadow-lg z-50 overflow-hidden">
                  <div className="px-3.5 py-2.5 border-b border-[#EDF2F7] flex items-center justify-between">
                    <span className="text-xs font-bold text-[#0F2942]">Notification Centre</span>
                    <button
                      type="button"
                      onClick={() => {
                        setShowNotifications(false);
                        navigate('/alerts');
                      }}
                      className="text-[11px] font-semibold text-[#1E4D7B] hover:underline"
                    >
                      View All Alerts
                    </button>
                  </div>
                  <div className="max-h-72 overflow-y-auto divide-y divide-[#EDF2F7]">
                    {notifications.items.length === 0 ? (
                      <p className="p-4 text-xs text-[#5B6F84] text-center">No notifications recorded.</p>
                    ) : (
                      notifications.items.slice(0, 8).map((n) => (
                        <div
                          key={n.id}
                          onClick={() => markRead(n.id)}
                          className={`p-3 text-xs cursor-pointer hover:bg-[#F8FAFC] ${!n.is_read ? 'bg-[#EFF5FB]/50' : ''}`}
                        >
                          <p className="font-semibold text-[#0F2942]">{n.title}</p>
                          <p className="text-[#5B6F84] mt-0.5 line-clamp-2">{n.message}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* User Profile */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setShowProfile((v) => !v);
                  setShowNotifications(false);
                }}
                aria-label="User profile menu"
                className="flex items-center gap-1.5 px-2 py-1 rounded-md border border-[#DCE4EE] bg-white hover:bg-[#F3F6FA]"
              >
                <div className="w-6 h-6 rounded-full bg-[#1E4D7B] text-white text-[11px] font-bold flex items-center justify-center">
                  {(user?.full_name || 'U').slice(0, 2).toUpperCase()}
                </div>
                <span className="hidden md:inline text-xs font-semibold text-[#0F2942] max-w-[80px] truncate">
                  {user?.username}
                </span>
              </button>
              {showProfile && (
                <div className="absolute right-0 mt-2 w-60 bg-white border border-[#DCE4EE] rounded-lg shadow-lg z-50 p-3 space-y-2 text-xs">
                  <div className="pb-2 border-b border-[#EDF2F7]">
                    <p className="font-bold text-[#0F2942]">{user?.full_name}</p>
                    <p className="text-[#5B6F84]">{user?.email}</p>
                    <p className="mt-1 text-[11px] font-semibold text-[#1E4D7B]">
                      {user?.roles.map((r) => r.name).join(', ')}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={logout}
                    className="w-full text-left px-2 py-1.5 rounded hover:bg-[#FEF2F2] text-[#DC2626] flex items-center gap-2"
                  >
                    <LogOut className="w-3.5 h-3.5" /> Sign Out
                  </button>
                </div>
              )}
            </div>

            {/* Mobile Nav Toggle */}
            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              aria-label="Toggle navigation menu"
              className="lg:hidden p-1.5 rounded-md border border-[#DCE4EE] text-[#0F2942]"
            >
              {mobileMenuOpen ? <X className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
            </button>
          </div>
        </div>

        {/* Mobile/Tablet Horizontal Drawer */}
        {mobileMenuOpen && (
          <div className="lg:hidden border-t border-[#DCE4EE] bg-white px-4 py-3 grid grid-cols-2 sm:grid-cols-4 gap-2">
            {PRIMARY_NAV.map((item) => {
              const Icon = item.icon;
              const isActive = item.match.includes(location.pathname);
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileMenuOpen(false)}
                  className={`px-3 py-2 rounded-md text-xs font-semibold flex items-center gap-1.5 ${
                    isActive ? 'bg-[#1E4D7B] text-white' : 'bg-[#F8FAFC] text-[#0F2942]'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{item.fullLabel || item.label}</span>
                </Link>
              );
            })}
          </div>
        )}

        {/* Contextual Horizontal Sub-Navigation Row */}
        {subTabs.length > 0 && (
          <div className="bg-[#F8FAFC] border-t border-[#EDF2F7]">
            <div className="max-w-[1600px] mx-auto px-3 sm:px-5 flex items-center gap-1 overflow-x-auto py-1.5">
              {subTabs.map((tab) => (
                <NavLink
                  key={tab.to}
                  to={tab.to}
                  className={({ isActive }) =>
                    `px-3 py-1 rounded text-xs font-medium whitespace-nowrap transition-colors ${
                      isActive
                        ? 'bg-white text-[#1E4D7B] border border-[#DCE4EE] shadow-sm font-semibold'
                        : 'text-[#5B6F84] hover:text-[#0F2942]'
                    }`
                  }
                >
                  {tab.label}
                </NavLink>
              ))}
            </div>
          </div>
        )}
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-[1600px] w-full mx-auto px-3 sm:px-5 py-4 sm:py-5">
        <Outlet />
      </main>
    </div>
  );
};
