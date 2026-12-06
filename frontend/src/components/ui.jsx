import { STATUS } from '../utils/format.js'

export function StatusBadge({ status }) {
  const meta = STATUS[status] ?? { label: status, badge: 'text-bg-secondary' }
  return <span className={`badge ${meta.badge}`}>{meta.label}</span>
}

export function Spinner({ label = 'Loading…' }) {
  return (
    <div className="d-flex justify-content-center py-4">
      <div className="spinner-border text-primary" role="status">
        <span className="visually-hidden">{label}</span>
      </div>
    </div>
  )
}

// Shows every message of an ApiError (or any Error) as a list.
export function ErrorAlert({ error, className = '' }) {
  if (!error) return null
  const messages = error.messages ?? [error.message ?? String(error)]
  return (
    <div className={`alert alert-danger ${className}`} role="alert">
      {messages.length === 1 ? (
        messages[0]
      ) : (
        <ul className="mb-0 ps-3">
          {messages.map((m) => (
            <li key={m}>{m}</li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function Pagination({ page, pageSize, count, onChange }) {
  const pages = Math.max(1, Math.ceil(count / pageSize))
  if (pages <= 1) return null
  return (
    <nav className="d-flex align-items-center justify-content-between mt-3" aria-label="Pagination">
      <span className="text-body-secondary small">
        Page {page} of {pages} · {count} total
      </span>
      <ul className="pagination pagination-sm mb-0">
        <li className={`page-item ${page <= 1 ? 'disabled' : ''}`}>
          <button type="button" className="page-link" onClick={() => onChange(page - 1)} disabled={page <= 1}>
            Previous
          </button>
        </li>
        <li className={`page-item ${page >= pages ? 'disabled' : ''}`}>
          <button type="button" className="page-link" onClick={() => onChange(page + 1)} disabled={page >= pages}>
            Next
          </button>
        </li>
      </ul>
    </nav>
  )
}

// Minimal React-controlled Bootstrap modal (no Bootstrap JS needed).
export function Modal({ title, children, footer, onClose }) {
  return (
    <>
      <div className="modal d-block" tabIndex="-1" role="dialog" aria-modal="true" onClick={onClose}>
        <div className="modal-dialog modal-dialog-centered" onClick={(e) => e.stopPropagation()}>
          <div className="modal-content">
            <div className="modal-header">
              <h2 className="modal-title h5">{title}</h2>
              <button type="button" className="btn-close" aria-label="Close" onClick={onClose} />
            </div>
            <div className="modal-body">{children}</div>
            {footer && <div className="modal-footer">{footer}</div>}
          </div>
        </div>
      </div>
      <div className="modal-backdrop show" />
    </>
  )
}

// Buttons for last / this / next year (or any list of years).
export function YearPicker({ value, onChange, years }) {
  return (
    <div className="btn-group btn-group-sm" role="group" aria-label="Year">
      {years.map((y) => (
        <button
          key={y}
          type="button"
          className={`btn ${y === value ? 'btn-secondary' : 'btn-outline-secondary'}`}
          aria-pressed={y === value}
          onClick={() => onChange(y)}
        >
          {y}
        </button>
      ))}
    </div>
  )
}

// Page title row: big heading, optional subtitle and right-side actions.
export function PageHeader({ title, subtitle, actions, back }) {
  return (
    <div className="mb-4">
      {back}
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2">
        <h1 className="h3 mb-0">{title}</h1>
        {actions && <div className="d-flex flex-wrap align-items-center gap-2">{actions}</div>}
      </div>
      {subtitle && <p className="text-body-secondary mb-0 mt-1">{subtitle}</p>}
    </div>
  )
}

// Light rounded section (see .app-panel) with an optional title row.
export function Panel({ title, actions, children, className = '' }) {
  return (
    <section className={`app-panel ${className}`}>
      {(title || actions) && (
        <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
          {title && <h2 className="app-panel-title">{title}</h2>}
          {actions}
        </div>
      )}
      {children}
    </section>
  )
}
