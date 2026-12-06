import { useState } from 'react'
import { Link } from 'react-router-dom'
import { leavesApi } from '../../api.js'
import { useAsync } from '../../hooks/useAsync.js'
import {
  daysOfMonth,
  formatDate,
  formatMonth,
  isoDate,
  pythonToJsWeekday,
  shiftMonth,
  todayISO,
} from '../../utils/format.js'
import { ErrorAlert } from '../ui.jsx'

const WEEKDAYS = ['Su', 'Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa']

// "Events": a month calendar with today, public holidays and days when someone on the
// team is on approved leave (dot). Weekend days come from the server config (BR-21).
export default function EventsPanel() {
  const [today] = useState(() => todayISO())
  const [ty, tm] = today.split('-').map(Number)
  const [{ year, month }, setMonth] = useState({ year: ty, month: tm })

  const days = daysOfMonth(year, month)
  const start = isoDate(year, month, 1)
  const end = days[days.length - 1].iso
  const { data, error } = useAsync(() => leavesApi.calendar(start, end), [start, end])

  const weekend = new Set((data?.weekend_days ?? []).map(pythonToJsWeekday))
  const holidays = new Map((data?.holidays ?? []).map((h) => [h.date, h.name]))
  const busy = new Set()
  for (const e of data?.entries ?? []) {
    for (const d of days) if (e.start_date <= d.iso && d.iso <= e.end_date) busy.add(d.iso)
  }

  // Leading blanks so the 1st lands under its weekday (weeks start on Sunday).
  const cells = [...Array(days[0].weekday).fill(null), ...days]
  const weeks = []
  for (let i = 0; i < cells.length; i += 7) weeks.push(cells.slice(i, i + 7))

  const todayHoliday = holidays.get(today)
  const upcoming = (data?.holidays ?? []).filter((h) => h.date >= today)

  return (
    <section className="app-panel h-100">
      <h2 className="app-panel-title mb-3">Events</h2>
      <div className="app-tile p-3">
        <div className="d-flex align-items-center justify-content-between mb-3">
          <span className="fs-5 fw-semibold">{formatMonth(year, month)}</span>
          <div className="d-flex gap-2">
            <button
              type="button"
              className="app-round-btn"
              style={{ width: 34, height: 34 }}
              aria-label="Previous month"
              onClick={() => setMonth(shiftMonth(year, month, -1))}
            >
              <i className="bi bi-chevron-left" aria-hidden="true" />
            </button>
            <button
              type="button"
              className="app-round-btn"
              style={{ width: 34, height: 34 }}
              aria-label="Next month"
              onClick={() => setMonth(shiftMonth(year, month, 1))}
            >
              <i className="bi bi-chevron-right" aria-hidden="true" />
            </button>
          </div>
        </div>

        <ErrorAlert error={error} />
        <table className="mini-cal">
          <thead>
            <tr>
              {WEEKDAYS.map((w) => (
                <th key={w} scope="col">
                  {w}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {weeks.map((week, i) => (
              <tr key={i}>
                {Array.from({ length: 7 }, (_, j) => {
                  const d = week[j]
                  if (!d) return <td key={j} />
                  const classes = [
                    'day',
                    d.iso === today ? 'today' : '',
                    holidays.has(d.iso) ? 'holiday' : weekend.has(d.weekday) || d.iso < today ? 'muted' : '',
                  ].join(' ')
                  const label = [formatDate(d.iso), holidays.get(d.iso), busy.has(d.iso) ? 'team leave' : null]
                    .filter(Boolean)
                    .join(' · ')
                  return (
                    <td key={j}>
                      <div className={classes} title={label} aria-label={label}>
                        {d.day}
                        {busy.has(d.iso) && <span className="dot" />}
                      </div>
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>

        <div className="mt-4">
          <div className="fw-semibold">Today</div>
          <div className="text-body-secondary">{todayHoliday ? `${todayHoliday} (public holiday)` : 'No holiday today'}</div>
        </div>
        <div className="mt-3">
          <div className="fw-semibold">Upcoming holidays</div>
          {upcoming.length === 0 ? (
            <div className="text-body-secondary">No upcoming holidays this month</div>
          ) : (
            <ul className="list-unstyled mb-0">
              {upcoming.map((h) => (
                <li key={h.date} className="text-body-secondary">
                  {h.name} · {formatDate(h.date)}
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="d-flex flex-wrap gap-3 small text-body-secondary mt-3">
          <span>
            <span className="d-inline-block rounded-circle me-1 align-middle" style={{ width: 8, height: 8, background: 'var(--app-accent)' }} />
            Team leave
          </span>
          <span style={{ color: '#c2410c' }}>■ Holiday</span>
          <Link to="/calendar" className="ms-auto text-decoration-none fw-semibold">
            Full calendar
          </Link>
        </div>
      </div>
    </section>
  )
}
