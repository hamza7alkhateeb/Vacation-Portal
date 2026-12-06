import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from './AuthContext.js'

// UX only: redirects anonymous users to /login. The API enforces auth itself (BR-05).
export default function RequireAuth() {
  const { user, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <div className="d-flex justify-content-center py-5">
        <div className="spinner-border text-primary" role="status">
          <span className="visually-hidden">Loading…</span>
        </div>
      </div>
    )
  }

  if (!user) return <Navigate to="/login" replace state={{ from: location }} />

  return <Outlet />
}
