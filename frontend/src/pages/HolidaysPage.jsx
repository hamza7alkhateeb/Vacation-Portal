import { useState } from 'react'
import { leavesApi } from '../api.js'
import { useAuth } from '../auth/AuthContext.js'
import { ErrorAlert, PageHeader, Panel, Spinner, YearPicker } from '../components/ui.jsx'
import { useAsync } from '../hooks/useAsync.js'
import { formatDate, isHrAdmin } from '../utils/format.js'

function AddHolidayForm({ year, onAdded }) {
  const [date, setDate] = useState('')
  const [name, setName] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  async function handleSubmit(e) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const holiday = await leavesApi.addHoliday({ date, name: name.trim() })
      setDate('')
      setName('')
      onAdded(holiday)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Panel title="Add a public holiday" className="mb-4">
      <div className="app-tile">
        <ErrorAlert error={error} />
        <form className="row g-2 align-items-end" onSubmit={handleSubmit}>
          <div className="col-sm-4">
            <label htmlFor="holiday-date" className="form-label small">
              Date
            </label>
            <input
              id="holiday-date"
              type="date"
              className="form-control"
              min={`${year}-01-01`}
              max={`${year}-12-31`}
              value={date}
              onChange={(e) => setDate(e.target.value)}
              required
            />
          </div>
          <div className="col-sm-5">
            <label htmlFor="holiday-name" className="form-label small">
              Name
            </label>
            <input
              id="holiday-name"
              className="form-control"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>
          <div className="col-sm-3">
            <button type="submit" className="btn btn-primary w-100" disabled={busy || !date || !name.trim()}>
              {busy ? 'Adding…' : 'Add holiday'}
            </button>
          </div>
        </form>
        {/* BR-81: holidays are final once added, so warn before saving. */}
        <p className="form-text mb-0 mt-2">
          Holidays can't be edited or removed once added (BR-81). Approved leave is never recalculated.
        </p>
      </div>
    </Panel>
  )
}

export default function HolidaysPage() {
  const { user } = useAuth()
  const [currentYear] = useState(() => new Date().getFullYear())
  const [year, setYear] = useState(currentYear)
  const { data, error, loading, reload } = useAsync(() => leavesApi.holidays(year), [year])

  return (
    <div className="row justify-content-center">
      <div className="col-lg-8">
        <PageHeader title="Public holidays" subtitle="Public holidays don't count as leave days." />

        {/* UX only: the API refuses non-HR writes (BR-80). */}
        {isHrAdmin(user) && <AddHolidayForm year={year} onAdded={reload} />}

        <Panel
          title={data ? `${year} holidays (${data.results.length})` : `${year} holidays`}
          actions={<YearPicker value={year} onChange={setYear} years={[currentYear - 1, currentYear, currentYear + 1]} />}
        >
          <ErrorAlert error={error} />
          {loading && !data ? (
            <Spinner />
          ) : (
            data &&
            (data.results.length === 0 ? (
              <div className="app-tile text-center text-body-secondary py-4">No public holidays for {year}.</div>
            ) : (
              <ul className="list-unstyled d-flex flex-column gap-2 mb-0">
                {data.results.map((h) => (
                  <li key={h.id} className="app-tile d-flex align-items-center gap-3 py-2">
                    <span className="app-icon-circle pill-annual">
                      <i className="bi bi-sun" aria-hidden="true" />
                    </span>
                    <span className="fw-semibold flex-grow-1">{h.name}</span>
                    <span className="text-body-secondary small">{formatDate(h.date)}</span>
                  </li>
                ))}
              </ul>
            ))
          )}
        </Panel>
      </div>
    </div>
  )
}
