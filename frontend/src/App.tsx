import type { ReactNode } from 'react'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider, useAuth } from './hooks/useAuth'
import AdminLayout from './components/AdminLayout'
import LoginPage from './pages/LoginPage'
import RegisterPage from './pages/RegisterPage'
import DashboardPage from './pages/DashboardPage'
import VerificationListPage from './pages/VerificationListPage'
import VerificationDetailPage from './pages/VerificationDetailPage'
import NewVerificationPage from './pages/NewVerificationPage'
import FlowsPage from './pages/FlowsPage'
import ApiKeysPage from './pages/ApiKeysPage'
import WebhooksPage from './pages/WebhooksPage'
import PublicVerifyPage from './pages/public/PublicVerifyPage'

function Private({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return <div className="p-8 text-slate-500">Loading…</div>
  if (!user) return <Navigate to="/login" replace />
  return children
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/v/:token" element={<PublicVerifyPage />} />
          <Route element={<Private><AdminLayout /></Private>}>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/verifications" element={<VerificationListPage />} />
            <Route path="/verifications/new" element={<NewVerificationPage />} />
            <Route path="/verifications/:id" element={<VerificationDetailPage />} />
            <Route path="/flows" element={<FlowsPage />} />
            <Route path="/api-keys" element={<ApiKeysPage />} />
            <Route path="/webhooks" element={<WebhooksPage />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}
