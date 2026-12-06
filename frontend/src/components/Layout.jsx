import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/AuthContext.js'
import { ROLE_LABELS, canApprove, isHrAdmin, personName } from '../utils/format.js'
import Avatar from './Avatar.jsx'

export default function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  async function handleLogout() {
    await logout()
    navigate('/login', { replace: true })
  }

  const links = [
    { to: '/', label: 'Home', icon: 'bi-house-door', end: true },
    { to: '/requests', label: 'My requests', icon: 'bi-list-check', end: true },
    { to: '/requests/new', label: 'New request', icon: 'bi-plus-circle' },
    { to: '/calendar', label: 'Team calendar', icon: 'bi-calendar3' },
    { to: '/holidays', label: 'Public holidays', icon: 'bi-sun' },
    // UX only: the API refuses these to other roles (BR-05).
    ...(canApprove(user) ? [{ to: '/approvals', label: 'Approvals', icon: 'bi-check2-circle' }] : []),
    ...(isHrAdmin(user) ? [{ to: '/hr/balances', label: 'Employee balances', icon: 'bi-wallet2' }] : []),
  ]

  return (
    <>
      <nav className="app-rail" aria-label="Main">
        <Link to="/" className="app-logo" title="Vacation Portal" aria-label="Vacation Portal home">
          VP
        </Link>
        {links.map((l) => (
          <NavLink key={l.to} to={l.to} end={l.end} className="app-rail-link" title={l.label} aria-label={l.label}>
            <i className={`bi ${l.icon}`} aria-hidden="true" />
          </NavLink>
        ))}
      </nav>

      <div className="app-main">
        <header className="app-topbar">
          <div className="app-user">
            <div className="text-end lh-sm d-none d-sm-block">
              <div className="small fw-semibold">{personName(user)}</div>
              <div className="text-body-secondary" style={{ fontSize: '0.75rem' }}>
                {ROLE_LABELS[user.role] ?? user.role}
              </div>
            </div>
            <Avatar user={user} size={34} />
          </div>
          <button type="button" className="app-round-btn" onClick={handleLogout} title="Log out" aria-label="Log out">
            <i className="bi bi-box-arrow-right" aria-hidden="true" />
          </button>
        </header>
        <main>
          <Outlet />
        </main>
      </div>
    </>
  )
}
