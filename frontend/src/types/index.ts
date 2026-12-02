export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  is_active: boolean;
  phone?: string | null;
  roles: { slug: string; name: string }[];
  role_slugs: string[];
  permissions: string[];
  last_login_ist?: string | null;
}

export interface Locality {
  id: number;
  country: string;
  state: string;
  district: string;
  city: string;
  locality_name: string;
  focus_area: string;
  center_lat: number;
  center_lng: number;
  default_zoom: number;
  is_active: boolean;
  display_label: string;
  breadcrumb: string;
}

export interface ValveAsset {
  id: number;
  code?: string;
  valve_code?: string;
  name: string;
  zone_id?: number | null;
  latitude: number;
  longitude: number;
  valve_type: string;
  supports_position_control: boolean;
  confirmed_state: string;
  desired_state?: string | null;
  confirmed_position_pct?: number | null;
  upstream_pressure_bar?: number | null;
  downstream_pressure_bar?: number | null;
  connectivity_status: string;
  controller_feedback?: string | null;
  fault_state: string;
  auto_operation_enabled?: boolean;
  maintenance_lockout?: boolean;
  last_operation_ist?: string | null;
}

export interface TankAsset {
  id: number;
  code?: string;
  tank_code?: string;
  name: string;
  zone_id?: number | null;
  latitude: number;
  longitude: number;
  capacity_liters: number;
  current_level_pct?: number | null;
  current_volume_liters?: number | null;
  min_operating_pct?: number;
  max_safe_pct?: number;
  low_level_threshold_pct?: number;
  high_level_threshold_pct?: number;
  auto_fill_start_pct?: number;
  auto_fill_stop_pct?: number;
  auto_control_enabled?: boolean;
  overflow_protection_enabled?: boolean;
  inlet_flow_lpm?: number | null;
  outlet_flow_lpm?: number | null;
  sensor_status: string;
  last_telemetry_ist?: string | null;
  pumps?: PumpAsset[];
}

export interface PumpAsset {
  id: number;
  pump_code?: string;
  code?: string;
  name: string;
  tank_id?: number | null;
  zone_id?: number | null;
  latitude?: number;
  longitude?: number;
  rated_power_kw?: number | null;
  max_flow_lpm?: number | null;
  vfd_supported?: boolean;
  confirmed_state: string;
  connectivity_status: string;
  fault_state: string;
  maintenance_lockout?: boolean;
  min_run_minutes?: number;
  max_run_minutes?: number;
  restart_delay_seconds?: number;
}

export interface OverviewResponse {
  timezone: string;
  server_time_ist: string;
  system_connection_status: 'connected' | 'disconnected';
  locality: {
    id: number;
    display_label: string;
    breadcrumb: string;
    center_lat: number;
    center_lng: number;
    default_zoom: number;
  } | null;
  metrics: {
    registered_tanks: number;
    tank_storage_capacity_liters: number;
    current_tank_level_pct: number | null;
    current_tank_volume_liters: number | null;
    incoming_water_flow_lpm: number | null;
    network_pressure_bar: number | null;
    active_zones: number;
    total_zones: number;
    connected_sensors: number;
    total_sensors: number;
    operational_motorised_valves: number;
    total_motorised_valves: number;
    open_complaints: number;
  };
  map_data: {
    zones: any[];
    tanks: TankAsset[];
    pumps: PumpAsset[];
    pipelines: any[];
    valves: ValveAsset[];
    sensors: any[];
    household_meters_count: number;
    fault_markers: any[];
  };
  panels: {
    tank_summary: any[];
    recent_anomalies: any[];
    upcoming_schedules: any[];
    recent_complaints: any[];
    consumption_summary: {
      today_kl: number | null;
      meters_registered: number;
      has_readings: boolean;
    };
    pending_approvals: any[];
  };
}
