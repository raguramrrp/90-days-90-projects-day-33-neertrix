import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../App';
import { AuthProvider } from '../hooks/useAuth';
import { api } from '../services/api';

const mockAdminUser = {
  id: 1,
  username: 'admin',
  email: 'admin@neertrix.local',
  full_name: 'System Administrator',
  is_active: true,
  roles: [{ slug: 'system_administrator', name: 'System Administrator' }],
  role_slugs: ['system_administrator'],
  permissions: ['assets.read', 'valve.operate', 'settings.manage'],
};

const emptyOverview = {
  timezone: 'Asia/Kolkata',
  server_time_ist: '2026-12-02T19:30:00+05:30',
  system_connection_status: 'disconnected',
  locality: {
    id: 1,
    display_label: 'Shanthi Nagar - Palayamkottai',
    breadcrumb: 'Tirunelveli Corporation / Palayamkottai / Shanthi Nagar',
    center_lat: 8.7205,
    center_lng: 77.744,
    default_zoom: 15,
  },
  metrics: {
    registered_tanks: 0,
    tank_storage_capacity_liters: 0,
    current_tank_level_pct: null,
    current_tank_volume_liters: null,
    incoming_water_flow_lpm: null,
    network_pressure_bar: null,
    active_zones: 0,
    total_zones: 0,
    connected_sensors: 0,
    total_sensors: 0,
    operational_motorised_valves: 0,
    total_motorised_valves: 0,
    open_complaints: 0,
  },
  map_data: {
    zones: [],
    tanks: [],
    pumps: [],
    pipelines: [],
    valves: [],
    sensors: [],
    household_meters_count: 0,
    fault_markers: [],
  },
  panels: {
    tank_summary: [],
    recent_anomalies: [],
    upcoming_schedules: [],
    recent_complaints: [],
    consumption_summary: { today_kl: null, meters_registered: 0, has_readings: false },
    pending_approvals: [],
  },
};

describe('NEERTRIX Frontend Workflows', () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it('renders login page when unauthenticated and blocks unauthenticated access', async () => {
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/']}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    );
    expect(await screen.findByText(/Sign In to Control Platform/i)).toBeInTheDocument();
  });

  it('displays operational overview cleanly when authenticated', async () => {
    localStorage.setItem('neertrix_token', 'test-token');
    vi.spyOn(api, 'get').mockImplementation(async (path: string) => {
      if (path === '/auth/me') return mockAdminUser;
      if (path === '/overview') return emptyOverview;
      if (path === '/notifications') return { unread_count: 0, items: [] };
      return [];
    });

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/']}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    );

    expect(await screen.findByText(/No verified assets registered yet/i)).toBeInTheDocument();
    expect(screen.getByText(/Water Distribution Control/i)).toBeInTheDocument();
    expect(screen.getAllByText(/DISCONNECTED/i).length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText(/Unavailable/i).length).toBeGreaterThanOrEqual(2);
  });

  it('opens valve command confirmation modal before transmitting', async () => {
    localStorage.setItem('neertrix_token', 'test-token');
    const controlValve = {
      id: 1,
      valve_code: 'VLV-SN-04',
      name: 'South Control Valve',
      latitude: 8.718,
      longitude: 77.742,
      valve_type: 'motorised',
      supports_position_control: true,
      confirmed_state: 'closed',
      confirmed_position_pct: 0,
      upstream_pressure_bar: 2.4,
      downstream_pressure_bar: 1.2,
      connectivity_status: 'online',
      fault_state: 'none',
    };

    vi.spyOn(api, 'get').mockImplementation(async (path: string) => {
      if (path === '/auth/me') return mockAdminUser;
      if (path === '/overview') return emptyOverview;
      if (path === '/notifications') return { unread_count: 0, items: [] };
      if (path === '/valves') return [controlValve];
      if (path.startsWith('/commands')) return [];
      return [];
    });

    vi.spyOn(api, 'post').mockResolvedValue({
      preview: true,
      command_preview: {
        target_asset: 'South Control Valve (VLV-SN-04)',
        safety_checks: { device_connected: true, controllable: true, warnings: [] },
      },
    });

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/valves']}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    );

    const openBtn = await screen.findByRole('button', { name: /Open/i });
    await userEvent.click(openBtn);

    await waitFor(() => {
      expect(screen.getByText(/Confirm Valve Operation/i)).toBeInTheDocument();
    });
  });

  it('enforces role restriction banner on User Administration for non-admin', async () => {
    localStorage.setItem('neertrix_token', 'test-token');
    vi.spyOn(api, 'get').mockImplementation(async (path: string) => {
      if (path === '/auth/me') {
        return {
          ...mockAdminUser,
          role_slugs: ['read_only_analyst'],
          roles: [{ slug: 'read_only_analyst', name: 'Read-only Analyst' }],
          permissions: ['assets.read'],
        };
      }
      if (path === '/overview') return emptyOverview;
      if (path === '/notifications') return { unread_count: 0, items: [] };
      return [];
    });

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={['/users']}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    );

    expect(await screen.findByText(/Administrator Permission Required/i)).toBeInTheDocument();
  });
});
