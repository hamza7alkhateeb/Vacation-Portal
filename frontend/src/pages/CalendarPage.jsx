import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { authApi, leavesApi } from '../api.js'
import { useAuth } from '../auth/AuthContext.js'
import { ErrorAlert, PageHeader, Panel, Spinner } from '../components/ui.jsx'
import { useAsync } from '../hooks/useAsync.js'
import {
  daysOfMonth,
  formatDate,
  formatMonth,
  isHrAdmin,
  isoDate,
  personName,
  pythonToJsWeekday,
  shiftMonth,
  todayISO,
  weekdayInitial,
} from '../utils/format.js'

// Team calendar (§11): who is off and when. The API returns Approved leave only (BR-90),
// scoped to the user's team or everyone for HR (BR-91), with leave type but no reason (BR-92).

function groupByPerson(entries) {
  const rows = new Map()
  for (const e of entries) {
    if (!rows.has(e.owner.id)) rows.set(e.owner.id, { owner: e.owner, team: e.team, entries: [] })
    rows.get(e.owner.id).entries.push(e)
  }
  return [...rows.values()]
}

function Legend() {
  return (
    <div className="d-flex flex-wrap gap-3 small text-body-secondary mt-3">
      <span>
        <span className="cal-swatch cal-off me-1" /> Off
      </span>
      <span>
        <span className="cal-swatch cal-half me-1" /> Half day
      </span>
      <span>
        <span className="cal-swatch cal-nonworking me-1" /> Weekend / public holiday
      </span>
    </div>
  )
}

function CalendarGrid({ data, days, today, currentUserId, showTeam }) {
  const weekend = new Set(data.weekend_days.map(pythonToJsWeekday))
  const holidays = new Map(data.holidays.map((h) => [h.date, h.name]))
  const rows = groupByPerson(data.entries)

  if (rows.length === 0) {
    return <p className="text-body-secondary text-center py-4 mb-0">Nobody is on approved leave this month.</p>
  }

  const nonWorking = (d) => weekend.has(d.weekday) || holidays.has(d.iso)

  return (
    <div className="table-responsive">
      <table className="table table-bordered cal-table mb-0">
        <thead>
          <tr>
            <th scope="col" className="cal-name">
              Name
            </th>
            {days.map((d) => (
              <th
                key={d.iso}
                scope="col"
                className={`fw-normal ${nonWorking(d) ? 'cal-nonworking' : ''} ${d.iso === today ? 'cal-today' : ''}`}
                title={holidays.get(d.iso) ?? formatDate(d.iso)}
              >
                <div className="text-body-secondary">{weekdayInitial(d.weekday)}</div>
                <div>{d.day}</div>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.owner.id}>
              <th scope="row" className="cal-name fw-normal">
                {personName(row.owner)}
                {row.owner.id === currentUserId && <span className="text-body-secondary"> (you)</span>}
                {showTeam && row.team && <div className="small text-body-secondary">{row.team}</div>}
              </th>
              {days.map((d) => {
                const entry = row.entries.find((e) => e.start_date <= d.iso && d.iso <= e.end_date)
                let cls = nonWorking(d) ? 'cal-nonworking' : ''
                let label = ''
                if (entry) {
                  cls = nonWorking(d) ? 'cal-off-light' : entry.half_day ? 'cal-half' : 'cal-off'
                  label = `${personName(row.owner)} off on ${formatDate(d.iso)}${entry.half_day ? ' (half day)' : ''}`
                }
                return <td key={d.iso} className={cls} title={label || undefined} aria-label={label || undefined} />
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function CalendarPage() {
  const { user } = useAuth()
  const hr = isHrAdmin(user)
  const [params, setParams] = useSearchParams()
  const [today] = useState(() => todayISO())

  const [ty, tm] = today.split('-').map(Number)
  const match = /^(\d{4})-(\d{2})$/.exec(params.get('month') ?? '')
  const year = match ? Number(match[1]) : ty
  const month = match ? Number(match[2]) : tm
  const team = params.get('team') ?? ''

  const days = daysOfMonth(year, month)
  const start = isoDate(year, month, 1)
  const end = days[days.length - 1].iso

  const { data, error, loading } = useAsync(
    () => leavesApi.calendar(start, end, team || undefined),
    [start, end, team],
  )
  const { data: teams } = useAsync(() => (hr ? authApi.teams() : Promise.resolve([])), [hr])

  function update(next) {
    setParams((prev) => {
      const p = new URLSearchParams(prev)
      for (const [k, v] of Object.entries(next)) {
        if (v) p.set(k, v)
        else p.delete(k)
      }
      return p
    })
  }

  function goTo(delta) {
    const m = shiftMonth(year, month, delta)
    update({ month: `${m.year}-${String(m.month).padStart(2, '0')}` })
  }

  const isCurrentMonth = year === ty && month === tm

  return (
    <>
      <PageHeader
        title="Team calendar"
        subtitle={hr ? 'Approved leave for everyone.' : 'Approved leave in your team.'}
      />

      <Panel
        title={formatMonth(year, month)}
        actions={
          <div className="d-flex flex-wrap align-items-center gap-2">
            {hr && (
              <select
                className="form-select form-select-sm w-auto"
                aria-label="Team"
                value={team}
                onChange={(e) => update({ team: e.target.value })}
              >
                <option value="">All teams</option>
                {teams?.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
            )}
            <button
              type="button"
              className="btn btn-sm btn-outline-primary rounded-pill px-3"
              disabled={isCurrentMonth}
              onClick={() => update({ month: null })}
            >
              Today
            </button>
            <button
              type="button"
              className="app-round-btn"
              style={{ width: 34, height: 34 }}
              aria-label="Previous month"
              onClick={() => goTo(-1)}
            >
              <i className="bi bi-chevron-left" aria-hidden="true" />
            </button>
            <button
              type="button"
              className="app-round-btn"
              style={{ width: 34, height: 34 }}
              aria-label="Next month"
              onClick={() => goTo(1)}
            >
              <i className="bi bi-chevron-right" aria-hidden="true" />
            </button>
          </div>
        }
      >
        <ErrorAlert error={error} />
        {loading && !data ? (
          <Spinner />
        ) : (
          data && (
            <>
              <div className="app-tile p-2">
                <CalendarGrid data={data} days={days} today={today} currentUserId={user.id} showTeam={hr && !team} />
              </div>
              <Legend />
              {data.holidays.length > 0 && (
                <p className="small text-body-secondary mt-2 mb-0">
                  Public holidays: {data.holidays.map((h) => `${h.name} (${formatDate(h.date)})`).join(', ')}
                </p>
              )}
            </>
          )
        )}
      </Panel>
    </>
  )
}
