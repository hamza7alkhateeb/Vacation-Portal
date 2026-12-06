import { Link } from 'react-router-dom'
import { formatDateRange, formatDays, personName } from '../utils/format.js'
import RequestActions from './RequestActions.jsx'
import { StatusBadge } from './ui.jsx'

/**
 * @param requests   page of leave requests
 * @param showOwner  add an "Employee" column (approvals view)
 * @param actions    optional list passed to RequestActions `only`
 * @param onChanged  called after any row action, to reload the list
 */
export default function RequestTable({ requests, showOwner = false, actions, onChanged, emptyText }) {
  if (requests.length === 0) {
    return <p className="text-body-secondary py-4 text-center mb-0">{emptyText ?? 'No requests.'}</p>
  }

  return (
    <div className="table-responsive">
      <table className="table table-hover align-middle mb-0">
        <thead>
          <tr>
            {showOwner && <th scope="col">Employee</th>}
            <th scope="col">Type</th>
            <th scope="col">Dates</th>
            <th scope="col" className="text-end">
              Days
            </th>
            <th scope="col">Status</th>
            {showOwner && <th scope="col">Reason</th>}
            <th scope="col" />
          </tr>
        </thead>
        <tbody>
          {requests.map((r) => (
            <tr key={r.id}>
              {showOwner && <td>{personName(r.owner)}</td>}
              <td>{r.leave_type_name}</td>
              <td>
                <Link to={`/requests/${r.id}`} className="text-decoration-none">
                  {formatDateRange(r.start_date, r.end_date)}
                </Link>
                {r.half_day && <span className="badge text-bg-info ms-2">Half day</span>}
              </td>
              <td className="text-end text-nowrap">{formatDays(r.days)}</td>
              <td>
                <StatusBadge status={r.status} />
              </td>
              {showOwner && (
                <td className="text-truncate" style={{ maxWidth: 240 }} title={r.reason}>
                  {r.reason}
                </td>
              )}
              <td className="text-end">
                <RequestActions request={r} only={actions} onDone={onChanged} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
