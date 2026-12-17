import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { I18nProvider } from './i18n/I18nContext';
import { AuthProvider } from './context/AuthContext';
import { DataProvider } from './context/DataContext';
import { ToastProvider } from './context/ToastContext';
import { AppLayout } from './components/layout/AppLayout';
import { RequireAuth } from './components/layout/RequireAuth';
import { LandingPage } from './pages/LandingPage';
import { LoginPage } from './pages/auth/LoginPage';
import { RegisterPage } from './pages/auth/RegisterPage';
import { DashboardPage } from './pages/DashboardPage';
import { AnalyzePage } from './pages/AnalyzePage';
import { DraftResultsPage, SavedResultsPage } from './pages/ResultsPage';
import { ChildrenPage } from './pages/ChildrenPage';
import { HistoryPage } from './pages/HistoryPage';
import { ReportsPage } from './pages/ReportsPage';
import { NotFoundPage } from './pages/NotFoundPage';
import { AdminOverviewPage } from './pages/admin/AdminOverviewPage';
import { AdminUsersPage } from './pages/admin/AdminUsersPage';
import { AdminFoodsPage } from './pages/admin/AdminFoodsPage';
import { ADMIN_NAV_ITEMS } from './components/layout/navItems';
import { PwaStatus } from './pwa/PwaStatus';

export default function App() {
  return (
    <I18nProvider>
      <AuthProvider>
        <DataProvider>
          <ToastProvider>
            <PwaStatus />
            <BrowserRouter>
              <Routes>
                <Route path="/" element={<LandingPage />} />
                <Route path="/login" element={<LoginPage />} />
                <Route path="/register" element={<RegisterPage />} />
                <Route path="/app" element={<RequireAuth><AppLayout /></RequireAuth>}>
                  <Route index element={<DashboardPage />} />
                  <Route path="analyze" element={<AnalyzePage />} />
                  <Route path="analyze/result" element={<DraftResultsPage />} />
                  <Route path="meals/:id" element={<SavedResultsPage />} />
                  <Route path="children" element={<ChildrenPage />} />
                  <Route path="history" element={<HistoryPage />} />
                  <Route path="reports" element={<ReportsPage />} />
                </Route>
                <Route path="/admin" element={<RequireAuth area="admin"><AppLayout nav={ADMIN_NAV_ITEMS} home="/admin" /></RequireAuth>}>
                  <Route index element={<AdminOverviewPage />} />
                  <Route path="users" element={<AdminUsersPage />} />
                  <Route path="foods" element={<AdminFoodsPage />} />
                </Route>
                <Route path="*" element={<NotFoundPage />} />
              </Routes>
            </BrowserRouter>
          </ToastProvider>
        </DataProvider>
      </AuthProvider>
    </I18nProvider>
  );
}
