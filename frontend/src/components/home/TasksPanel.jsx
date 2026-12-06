import { Link } from 'react-router-dom'
import { leavesApi } from '../../api.js'
import { useAsync } from '../../hooks/useAsync.js'
import { canApprove, formatDateRange, personName } from '../../utils/format.js'
import Avatar from '../Avatar.jsx'
import LeaveTypePill from '../LeaveTypePill.jsx'
import { ErrorAlert, Spinner } from '../ui.jsx'

const LIMIT = 5

// "My Tasks": for Managers/HR, Pending requests they can decide now; for Employees,
// their own requests still waiting for a decision.
export default function TasksPanel({ user }) {
  const approver = canApprove(user)
  const { data, error, loading } = useAsync(
    () => leavesApi.listRequests({ scope: approver ? 'team' : 'mine', status: 'PENDING', page_size: LIMIT }),
    [approver],
  )

  // HR sees its own Pending requests in team scope but can't decide them (BR-03).
  const items = approver ? (data?.results ?? []).filter((r) => r.allowed_actions.includes('approve')) : (data?.results ?? [])
  const hidden = (data?.results.length ?? 0) - items.length
  const count = data ? data.count - hidden : null
  const listLink = approver ? '/approvals' : '/requests?status=PENDING'

  return (
    <section className="app-panel">
      <div className="d-flex align-items-center justify-content-between mb-3">
        <h2 className="app-panel-title">
          {approver ? 'My Tasks' : 'Waiting for approval'}
          {count !== null && ` (${count})`}
        </h2>
        <Link to={listLink} className="app-round-btn" style={{ width: 32, height: 32 }} title="Open" aria-label="Open">
          <i className="bi bi-arrow-up-right" aria-hidden="true" />
        </Link>
      </div>

      <ErrorAlert error={error} />
      {loading && !data ? (
        <Spinner />
      ) : items.length === 0 ? (
        <div className="app-tile text-center py-4">
          <span className="app-icon-circle bg-body-tertiary mb-2" style={{ width: 48, height: 48 }}>
            <i className="bi bi-file-earmark-text fs-4 text-body-secondary" aria-hidden="true" />
          </span>
          <div className="fw-semibold">No tasks</div>
          <div className="small text-body-secondary">You&apos;ve got nothing on your plate right now.</div>
        </div>
      ) : (
        <div className="d-flex flex-column gap-2">
          {items.map((r) => (
            <Link
              key={r.id}
              to={`/requests/${r.id}`}
              className="app-tile d-flex align-items-center gap-3 text-decoration-none text-body"
            >
              <Avatar user={r.owner} />
              <div className="flex-grow-1 min-w-0">
                <div className="fw-semibold text-truncate">{approver ? personName(r.owner) : r.leave_type_name}</div>
                <small className="text-body-secondary">{formatDateRange(r.start_date, r.end_date)}</small>
              </div>
              {approver ? (
                <LeaveTypePill code={r.leave_type_code} name={r.leave_type_name} />
              ) : (
                <span className="badge text-bg-warning">Pending</span>
              )}
            </Link>
          ))}
        </div>
      )}
    </section>
  )
}
