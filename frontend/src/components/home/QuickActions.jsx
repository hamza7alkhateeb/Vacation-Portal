import { Link } from 'react-router-dom'
import { canApprove, isHrAdmin } from '../../utils/format.js'

// Shortcuts to the main screens. Role-based entries are UX only (BR-05).
export default function QuickActions({ user }) {
  const actions = [
    ...(canApprove(user) ? [{ to: '/approvals', label: 'Approvals & Requests', icon: 'bi-check2-circle' }] : []),
    { to: '/requests', label: 'My requests', icon: 'bi-list-check' },
    { to: '/calendar', label: 'Team calendar', icon: 'bi-calendar3' },
    ...(isHrAdmin(user)
      ? [
          { to: '/hr/balances', label: 'Employee balances', icon: 'bi-wallet2' },
          { to: '/holidays', label: 'Public holidays', icon: 'bi-sun' },
        ]
      : []),
  ]

  return (
    <section className="app-panel">
      <h2 className="app-panel-title mb-3">Quick Actions</h2>
      <div className="d-flex flex-column gap-2">
        {actions.map((a) => (
          <Link
            key={a.to}
            to={a.to}
            className="app-tile d-flex align-items-center gap-3 text-decoration-none text-body"
          >
            <span className="app-icon-circle text-white" style={{ background: 'var(--app-ink)' }}>
              <i className={`bi ${a.icon}`} aria-hidden="true" />
            </span>
            <span className="fw-semibold flex-grow-1">{a.label}</span>
            <span className="text-primary fw-semibold small">View</span>
          </Link>
        ))}
      </div>
    </section>
  )
}
