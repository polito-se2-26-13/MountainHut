import { lazy, Suspense, useLayoutEffect } from 'react'
import { BrowserRouter, Navigate, Route, Routes, useLocation } from 'react-router'
import { ConfigProvider } from 'antd'
import { AuthProvider } from './auth/AuthContext.jsx'
import AccountMenu from './components/AccountMenu.jsx'
import ToastProvider from './components/ToastProvider.jsx'
import './App.css'

const HomePage = lazy(() => import('./pages/HomePage.jsx'))
const NotFoundPage = lazy(() => import('./pages/NotFoundPage.jsx'))
const RoleHomePage = lazy(() => import('./pages/RoleHomePage.jsx'))
const EmployeeSlotConfigPage = lazy(() => import('./pages/EmployeeSlotConfigPage.jsx'))
const StaffMenuManagementPage = lazy(() => import('./pages/StaffMenuManagementPage.jsx'))
const StaffReservationPage = lazy(() => import('./pages/StaffReservationPage.jsx'))
const StaffReservationManagementPage = lazy(() => import('./pages/StaffReservationManagementPage.jsx'))
const OccupancyPage = lazy(() => import('./pages/OccupancyPage.jsx'))
const CustomerBookingPage = lazy(() => import('./pages/CustomerBookingPage.jsx'))
const AvailabilityPage = lazy(() => import('./pages/AvailabilityPage.jsx'))
const MealTimesAndMenuPage = lazy(() => import('./pages/MealTimesAndMenuPage.jsx'))
const CustomerReservationHistoryPage = lazy(() => import('./pages/CustomerReservationHistoryPage.jsx'))
const ResetPasswordPage = lazy(() => import('./pages/ResetPasswordPage.jsx'))

// a new page opens at its top, not at the height the last one was scrolled to
function Pages() {
  const { pathname } = useLocation()
  // in braces: in new browsers scrollTo returns a promise, which React would take for a clean-up function
  useLayoutEffect(() => { window.scrollTo(0, 0) }, [pathname])
  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      {/* the forms are in the card of the home; the keys open it again with the right one if one address leads to the other */}
      <Route path="/login" element={<HomePage key="login" />} />
      <Route path="/forgot-password" element={<HomePage key="forgot" form="Forgot password" />} />
      <Route path="/set-password" element={<ResetPasswordPage />} />
      <Route path="/register" element={<HomePage key="register" form="Create account" />} />
      <Route path="/home/:role" element={<RoleHomePage />} />
      <Route path="/employee/slots" element={<EmployeeSlotConfigPage />} />
      <Route path="/employee/menus" element={<StaffMenuManagementPage />} />
      <Route path="/employee/reservations/new" element={<StaffReservationPage />} />
      <Route path="/employee/reservations" element={<StaffReservationManagementPage />} />
      <Route path="/employee/occupancy" element={<OccupancyPage />} />
      <Route path="/customer/book-table" element={<CustomerBookingPage />} />
      <Route path="/availability" element={<AvailabilityPage />} />
      <Route path="/meals" element={<MealTimesAndMenuPage />} />
      <Route path="/customer/reservations" element={<CustomerReservationHistoryPage />} />
      <Route path="/404" element={<NotFoundPage />} />
      <Route path="*" element={<Navigate to="/404" replace />} />
    </Routes>
  )
}

function App() {
  return (
    <ConfigProvider
      theme={{
        // wood and warm stone like the alpine club booking sites, walnut for the actions: browner than the error red
        token: {
          colorPrimary: '#7a4b2a',
          // antd keeps its own blue for link buttons unless told
          colorLink: '#7a4b2a',
          colorText: '#2b211a',
          colorTextSecondary: '#6b6158',
          colorBorder: '#c9bdaf',
          colorBgLayout: '#f1ede7',
          colorSuccess: '#2f6b3a',
          colorWarning: '#b7791f',
          colorError: '#b42318',
          borderRadius: 12,
          controlHeight: 44,
          fontFamily: '"Source Sans 3", system-ui, -apple-system, "Segoe UI", sans-serif',
          fontSize: 16,
          // menu options: the chosen one in light walnut, the one under the mouse in stone (antd derived a dark grey)
          controlItemBgActive: '#efe3d8',
          controlItemBgActiveHover: '#e8d8ca',
          controlItemBgHover: '#f1ede7',
        },
        components: {
          Button: { borderRadius: 999, fontWeight: 700, primaryShadow: 'none' },
          // the switch between sign-in and registration on the home, a pill like the buttons
          Segmented: { borderRadius: 999, borderRadiusSM: 999 },
          // the − and + of the party size get 44 px, big enough for a thumb
          InputNumber: { paddingInline: 14 },
          // from our 44 px controls antd made days of 49.5 px, a calendar of 382 px wider than a phone of 375
          DatePicker: { cellWidth: 44 },
        },
      }}
      // every button without a type is a stone pill (colours in App.css); a type or danger on a button still wins
      button={{ color: 'default', variant: 'filled' }}
    >
      <BrowserRouter>
        <AuthProvider>
          <ToastProvider>
            <AccountMenu />
            <Suspense fallback={<output className="route-loading late-note">Loading…</output>}>
              <Pages />
            </Suspense>
          </ToastProvider>
        </AuthProvider>
      </BrowserRouter>
    </ConfigProvider>
  )
}

export default App
