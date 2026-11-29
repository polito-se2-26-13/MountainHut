import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { ConfigProvider } from 'antd'
import { AuthProvider } from './auth/AuthContext.jsx'
import AccountMenu from './components/AccountMenu.jsx'
import ToastProvider from './components/ToastProvider.jsx'
import './App.css'

const HomePage = lazy(() => import('./pages/HomePage.jsx'))
const NotFoundPage = lazy(() => import('./pages/NotFoundPage.jsx'))
const RegisterPage = lazy(() => import('./pages/RegisterPage.jsx'))
const LoginPage = lazy(() => import('./pages/LoginPage.jsx'))
const RoleHomePage = lazy(() => import('./pages/RoleHomePage.jsx'))
const EmployeeSlotConfigPage = lazy(() => import('./pages/EmployeeSlotConfigPage.jsx'))
const StaffReservationPage = lazy(() => import('./pages/StaffReservationPage.jsx'))
const CustomerBookingPage = lazy(() => import('./pages/CustomerBookingPage.jsx'))
const AvailabilityPage = lazy(() => import('./pages/AvailabilityPage.jsx'))
const CustomerReservationHistoryPage = lazy(() => import('./pages/CustomerReservationHistoryPage.jsx'))
const ForgotPasswordPage = lazy(() => import('./pages/ForgotPasswordPage.jsx'))
const ResetPasswordPage = lazy(() => import('./pages/ResetPasswordPage.jsx'))

function App() {
  return (
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: '#1769aa',
          colorText: '#18212f',
          colorTextSecondary: '#64748b',
          colorBorder: '#cbd5e1',
          borderRadius: 8,
          controlHeight: 46,
          fontFamily: 'Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
          fontSize: 14,
        },
      }}
    >
      <BrowserRouter>
        <AuthProvider>
          <ToastProvider>
            <AccountMenu />
            <Suspense fallback={<output className="route-loading">Loading…</output>}>
              <Routes>
                <Route path="/" element={<HomePage />} />
                <Route path="/login" element={<LoginPage />} />
                <Route path="/forgot-password" element={<ForgotPasswordPage />} />
                <Route path="/reset-password" element={<ResetPasswordPage />} />
                <Route path="/set-password" element={<ResetPasswordPage />} />
                <Route path="/register" element={<RegisterPage />} />
                <Route path="/home/:role" element={<RoleHomePage />} />
                <Route path="/employee/slots" element={<EmployeeSlotConfigPage />} />
                <Route path="/employee/reservations/new" element={<StaffReservationPage />} />
                <Route path="/customer/book-table" element={<CustomerBookingPage />} />
                <Route path="/availability" element={<AvailabilityPage />} />
                <Route path="/customer/reservations" element={<CustomerReservationHistoryPage />} />
                <Route path="/404" element={<NotFoundPage />} />
                <Route path="*" element={<Navigate to="/404" replace />} />
              </Routes>
            </Suspense>
          </ToastProvider>
        </AuthProvider>
      </BrowserRouter>
    </ConfigProvider>
  )
}

export default App
