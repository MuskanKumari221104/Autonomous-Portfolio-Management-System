import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ToastProvider } from './context/ToastContext';
import { AppLayout } from './layouts/AppLayout';
import { DashboardPage } from './pages/DashboardPage';
import { FleetSimulationPage } from './pages/FleetSimulationPage';
import { LoginPage } from './pages/LoginPage';
import { MarketSearchPage } from './pages/MarketSearchPage';
import { OptimizerPage } from './pages/OptimizerPage';
import { PortfolioBookPage } from './pages/PortfolioBookPage';
import { RecommendationsPage } from './pages/RecommendationsPage';
import { RegisterPage } from './pages/RegisterPage';
import { RiskAnalyticsPage } from './pages/RiskAnalyticsPage';
import { SettingsPage } from './pages/SettingsPage';
import { TransactionsPage } from './pages/TransactionsPage';

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[#060b14] text-slate-400 text-sm">
        Initializing AegisQuant Workspace...
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export function App() {
  return (
    <ToastProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <AppLayout />
                </ProtectedRoute>
              }
            >
              <Route index element={<Navigate to="/dashboard" replace />} />
              <Route path="dashboard" element={<DashboardPage />} />
              <Route path="portfolio" element={<PortfolioBookPage />} />
              <Route path="risk" element={<RiskAnalyticsPage />} />
              <Route path="optimizer" element={<OptimizerPage />} />
              <Route path="recommendations" element={<RecommendationsPage />} />
              <Route path="market" element={<MarketSearchPage />} />
              <Route path="transactions" element={<TransactionsPage />} />
              <Route path="fleet" element={<FleetSimulationPage />} />
              <Route path="settings" element={<SettingsPage />} />
            </Route>
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ToastProvider>
  );
}

export default App;
