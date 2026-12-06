import { useState } from 'react'
import { Link } from 'react-router-dom'
import { leavesApi } from '../api.js'
import { useAsync } from '../hooks/useAsync.js'
import { addDaysISO, formatDateRange, personName, todayISO } from '../utils/format.js'
import Avatar from './Avatar.jsx'
import LeaveTypePill from './LeaveTypePill.jsx'
import { ErrorAlert, Spinner } from './ui.jsx'

const DAYS_AHEAD = 30

// Who is off today and in the next 30 days. Uses the team calendar API: Approved leave
// only (BR-90), own team or everyone for HR (BR-91). Shows the leave type (private types
// arrive masked as "Leave"); the reason is never sent to the browser (BR-92).
export default function WhosOff({ currentUserId }) {
  const [today] = useState(() => todayISO())
  const end = addDaysISO(today, DAYS_AHEAD)
  const { data, error, loading } = useAsync(() => leavesApi.calendar(today, end), [today, end])

  const entries = [...(data?.entries ?? [])].sort(
    (a, b) => a.start_date.localeCompare(b.start_date) || personName(a.owner).localeCompare(personName(b.owner)),
  )

  return (
    <section className="app-panel">
      <div className="d-flex align-items-center justify-content-between mb-3">
        <h2 className="app-panel-title">
          Who&apos;s Off{data && ` (${entries.length})`}
        </h2>
        <Link to="/calendar" className="small fw-semibold text-decoration-none">
          Calendar
        </Link>
      </div>
      <ErrorAlert error={error} />
      {loading && !data ? (
        <Spinner />
      ) : (
        data &&
        (entries.length === 0 ? (
          <div className="app-tile text-center text-body-secondary small py-4">
            Nobody is off in the next {DAYS_AHEAD} days.
          </div>
        ) : (
          <ul className="list-unstyled d-flex flex-column gap-2 mb-0 overflow-auto" style={{ maxHeight: 440 }}>
            {entries.map((e) => {
              const offToday = e.start_date <= today && today <= e.end_date
              return (
                <li key={e.id} className="app-tile d-flex align-items-center gap-3 py-2">
                  <Avatar user={e.owner} />
                  <div className="flex-grow-1 min-w-0">
                    <div className="fw-semibold text-truncate">
                      {personName(e.owner)}
                      {e.owner.id === currentUserId && <span className="fw-normal text-body-secondary"> (you)</span>}
                    </div>
                    <small className="text-body-secondary">{formatDateRange(e.start_date, e.end_date)}</small>
                  </div>
                  <div className="d-flex flex-column align-items-end gap-1">
                    <LeaveTypePill code={e.leave_type_code} name={e.leave_type_name} />
                    {offToday && <span className="badge rounded-pill text-bg-warning">Off today</span>}
                    {e.half_day && <span className="badge rounded-pill text-bg-info">Half day</span>}
                  </div>
                </li>
              )
            })}
          </ul>
        ))
      )}
    </section>
  )
}
