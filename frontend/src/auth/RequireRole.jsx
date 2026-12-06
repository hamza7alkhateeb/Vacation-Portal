import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from './AuthContext.js'

// UX only: sends users without one of `roles` back home. The API enforces
// every permission itself (BR-05), so this is never the real check.
export default function RequireRole({ roles }) {
  const { user } = useAuth()
  if (!roles.includes(user?.role)) return <Navigate to="/" replace />
  return <Outlet />
}
