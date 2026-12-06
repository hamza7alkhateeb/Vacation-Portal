import { Navigate, Route, Routes } from 'react-router-dom'
import RequireAuth from './auth/RequireAuth.jsx'
import RequireRole from './auth/RequireRole.jsx'
import Layout from './components/Layout.jsx'
import ApprovalsPage from './pages/ApprovalsPage.jsx'
import CalendarPage from './pages/CalendarPage.jsx'
import HolidaysPage from './pages/HolidaysPage.jsx'
import HomePage from './pages/HomePage.jsx'
import HrBalancesPage from './pages/HrBalancesPage.jsx'
import LoginPage from './pages/LoginPage.jsx'
import MyRequestsPage from './pages/MyRequestsPage.jsx'
import RequestDetailPage from './pages/RequestDetailPage.jsx'
import RequestFormPage from './pages/RequestFormPage.jsx'

function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route element={<Layout />}>
          <Route index element={<HomePage />} />
          <Route path="requests" element={<MyRequestsPage />} />
          <Route path="requests/new" element={<RequestFormPage />} />
          <Route path="requests/:id" element={<RequestDetailPage />} />
          <Route path="requests/:id/edit" element={<RequestFormPage />} />
          <Route path="calendar" element={<CalendarPage />} />
          <Route path="holidays" element={<HolidaysPage />} />
          <Route element={<RequireRole roles={['MANAGER', 'HR_ADMIN']} />}>
            <Route path="approvals" element={<ApprovalsPage />} />
          </Route>
          <Route element={<RequireRole roles={['HR_ADMIN']} />}>
            <Route path="hr/balances" element={<HrBalancesPage />} />
          </Route>
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default App
