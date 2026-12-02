import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { TopNavLayout } from './components/TopNavLayout';
import { AuthProvider, useAuth } from './hooks/useAuth';
import { AdminNetworkConfigPage } from './pages/AdminNetworkConfigPage';
import { AlertsPage } from './pages/AlertsPage';
import { AnalyticsReportsPage } from './pages/AnalyticsReportsPage';
import { AnomalyInvestigationPage } from './pages/AnomalyInvestigationPage';
import { AuditHistoryPage } from './pages/AuditHistoryPage';
import { ComplaintsPage } from './pages/ComplaintsPage';
import { DeviceManagementPage } from './pages/DeviceManagementPage';
import { DistributionSchedulePage } from './pages/DistributionSchedulePage';
import { HouseholdUsagePage } from './pages/HouseholdUsagePage';
import { LoginPage } from './pages/LoginPage';
import { NetworkMapPage } from './pages/NetworkMapPage';
import { OverviewPage } from './pages/OverviewPage';
import { PipelineMonitoringPage } from './pages/PipelineMonitoringPage';
import { PressureManagementPage } from './pages/PressureManagementPage';
import { TankManagementPage } from './pages/TankManagementPage';
import { UserAdminPage } from './pages/UserAdminPage';
import { ValveControlPage } from './pages/ValveControlPage';
import { WaterLossPage } from './pages/WaterLossPage';
import { WaterReroutingPage } from './pages/WaterReroutingPage';

const ProtectedRoute: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { user, loading } = useAuth();
  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-[#5B6F84]">Loading NEERTRIX...</div>;
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
};

export const AppRoutes: React.FC = () => {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <ProtectedRoute>
            <TopNavLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<OverviewPage />} />
        <Route path="network-map" element={<NetworkMapPage />} />
        <Route path="tanks" element={<TankManagementPage />} />
        <Route path="pipelines" element={<PipelineMonitoringPage />} />
        <Route path="valves" element={<ValveControlPage />} />
        <Route path="rerouting" element={<WaterReroutingPage />} />
        <Route path="schedules" element={<DistributionSchedulePage />} />
        <Route path="pressure" element={<PressureManagementPage />} />
        <Route path="household-usage" element={<HouseholdUsagePage />} />
        <Route path="water-loss" element={<WaterLossPage />} />
        <Route path="complaints" element={<ComplaintsPage />} />
        <Route path="anomalies" element={<AnomalyInvestigationPage />} />
        <Route path="alerts" element={<AlertsPage />} />
        <Route path="devices" element={<DeviceManagementPage />} />
        <Route path="analytics" element={<AnalyticsReportsPage />} />
        <Route path="users" element={<UserAdminPage />} />
        <Route path="audit" element={<AuditHistoryPage />} />
        <Route path="admin/network" element={<AdminNetworkConfigPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
};

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}
