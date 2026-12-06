import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { PAGE_SIZE, authApi, leavesApi } from '../api.js'
import BalanceCard from '../components/BalanceCard.jsx'
import Avatar from '../components/Avatar.jsx'
import { ErrorAlert, PageHeader, Pagination, Panel, Spinner, YearPicker } from '../components/ui.jsx'
import { useAsync } from '../hooks/useAsync.js'
import { useDebouncedValue } from '../hooks/useDebouncedValue.js'
import { ROLE_LABELS, formatDateTime, formatSignedDays, personName } from '../utils/format.js'

// HR Admin: view any employee's balances and adjust them (§2, BR-54, BR-55).
// The API enforces HR-only access; this page is just hidden from others in the menu.

function EmployeePicker({ selectedId, onSelect }) {
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const term = useDebouncedValue(search.trim())
  const { data, error, loading } = useAsync(() => authApi.users({ search: term, page }), [term, page])

  return (
    <Panel title="Employees">
      <div className="mb-3">
        <label htmlFor="employee-search" className="visually-hidden">
          Find an employee
        </label>
        <input
          id="employee-search"
          type="search"
          className="form-control"
          placeholder="Name or username"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
        />
      </div>
      <ErrorAlert error={error} />
      {loading && !data ? (
        <Spinner />
      ) : (
        data && (
          <>
            <div className="d-flex flex-column gap-2">
              {data.results.map((u) => {
                const selected = u.id === selectedId
                return (
                  <button
                    key={u.id}
                    type="button"
                    className="app-tile d-flex align-items-center gap-3 py-2 border-0 text-start w-100"
                    style={selected ? { boxShadow: 'inset 0 0 0 2px var(--app-accent)' } : undefined}
                    aria-current={selected}
                    onClick={() => onSelect(u.id)}
                  >
                    <Avatar user={u} size={34} />
                    <span className="min-w-0">
                      <span className="d-block fw-semibold text-truncate">{personName(u)}</span>
                      <small className="text-body-secondary">
                        {ROLE_LABELS[u.role]}
                        {u.team && ` · ${u.team.name}`}
                      </small>
                    </span>
                  </button>
                )
              })}
              {data.results.length === 0 && (
                <div className="app-tile text-body-secondary small text-center py-3">No matching employees.</div>
              )}
            </div>
            <Pagination page={page} pageSize={PAGE_SIZE} count={data.count} onChange={setPage} />
          </>
        )
      )}
    </Panel>
  )
}

function AdjustmentForm({ userId, year, types, onSaved }) {
  const balanceTypes = types.filter((t) => t.annual_allowance !== null) // Unpaid has no balance
  const [leaveType, setLeaveType] = useState(balanceTypes[0]?.id ?? '')
  const [amount, setAmount] = useState('')
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const amountNumber = Number(amount)
  const amountValid = amount !== '' && Number.isFinite(amountNumber) && amountNumber !== 0

  async function handleSubmit(e) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await leavesApi.addAdjustment({
        user: userId,
        leave_type: Number(leaveType),
        year,
        amount,
        reason: reason.trim(),
      })
      setAmount('')
      setReason('')
      onSaved()
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="app-tile mb-3" onSubmit={handleSubmit}>
      <div>
        <h3 className="h6 fw-semibold mb-3">Adjust {year} balance</h3>
        <ErrorAlert error={error} />
        <div className="row g-2 mb-2">
          <div className="col-sm-6">
            <label htmlFor="adj-type" className="form-label small">
              Leave type
            </label>
            <select
              id="adj-type"
              className="form-select"
              value={leaveType}
              onChange={(e) => setLeaveType(e.target.value)}
            >
              {balanceTypes.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
          </div>
          <div className="col-sm-6">
            <label htmlFor="adj-amount" className="form-label small">
              Days (use a minus sign to remove)
            </label>
            <input
              id="adj-amount"
              type="number"
              step="0.5"
              className="form-control"
              placeholder="e.g. 2 or -1.5"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              required
            />
          </div>
        </div>
        <div className="mb-3">
          <label htmlFor="adj-reason" className="form-label small">
            Reason <span className="text-danger">(required)</span>
          </label>
          <input
            id="adj-reason"
            className="form-control"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            required
          />
        </div>
        <button type="submit" className="btn btn-primary" disabled={busy || !amountValid || !reason.trim()}>
          {busy ? 'Saving…' : 'Save adjustment'}
        </button>
        <span className="form-text ms-3">A balance can't go below zero. Adjustments can't be edited later.</span>
      </div>
    </form>
  )
}

function AdjustmentLog({ adjustments }) {
  if (adjustments.length === 0) {
    return <p className="text-body-secondary small mb-0">No adjustments for this year.</p>
  }
  return (
    <div className="table-responsive">
      <table className="table table-sm align-middle mb-0">
        <thead>
          <tr>
            <th scope="col">When</th>
            <th scope="col">Type</th>
            <th scope="col" className="text-end">
              Days
            </th>
            <th scope="col">Reason</th>
            <th scope="col">By</th>
          </tr>
        </thead>
        <tbody>
          {adjustments.map((a) => (
            <tr key={a.id}>
              <td className="text-nowrap small">{formatDateTime(a.created_at)}</td>
              <td>{a.leave_type_name}</td>
              <td className={`text-end ${Number(a.amount) < 0 ? 'text-danger' : 'text-success'}`}>
                {formatSignedDays(a.amount)}
              </td>
              <td>{a.reason}</td>
              <td className="small">{personName(a.created_by)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function EmployeeBalances({ userId }) {
  const [currentYear] = useState(() => new Date().getFullYear())
  const [year, setYear] = useState(currentYear)
  const [logPage, setLogPage] = useState(1)
  const { data, error, loading, reload } = useAsync(
    () =>
      Promise.all([
        authApi.users({ id: userId }),
        leavesApi.types(),
        leavesApi.balances(year, userId),
        leavesApi.adjustments({ user: userId, year, page: logPage }),
      ]),
    [userId, year, logPage],
  )

  if (loading && !data) return <Spinner />
  if (error) return <ErrorAlert error={error} />

  const [users, types, balances, adjustments] = data
  const employee = users.results[0]
  if (!employee) return <ErrorAlert error={new Error('Employee not found.')} />

  return (
    <Panel>
      <div className="d-flex flex-wrap align-items-center justify-content-between gap-2 mb-3">
        <div className="d-flex align-items-center gap-3">
          <Avatar user={employee} size={44} />
          <div>
            <h2 className="h5 fw-semibold mb-0">{personName(employee)}</h2>
            <small className="text-body-secondary">
              {employee.username} · {ROLE_LABELS[employee.role]}
              {employee.team && ` · ${employee.team.name}`}
            </small>
          </div>
        </div>
        <YearPicker
          value={year}
          onChange={(y) => {
            setYear(y)
            setLogPage(1)
          }}
          years={[currentYear - 1, currentYear, currentYear + 1]}
        />
      </div>

      <div className="row g-2 mb-3">
        {balances.map((b) => (
          <div key={b.leave_type.id} className="col-sm-6">
            <BalanceCard balance={b} />
          </div>
        ))}
      </div>

      {/* key: reset the form when switching employee or year */}
      <AdjustmentForm key={`${userId}-${year}`} userId={userId} year={year} types={types} onSaved={reload} />

      <div className="app-tile">
        <h3 className="h6 fw-semibold">Adjustment history ({year})</h3>
        <AdjustmentLog adjustments={adjustments.results} />
        <Pagination page={logPage} pageSize={PAGE_SIZE} count={adjustments.count} onChange={setLogPage} />
      </div>
    </Panel>
  )
}

export default function HrBalancesPage() {
  const [params, setParams] = useSearchParams()
  const selectedId = Number(params.get('user')) || null

  return (
    <>
      <PageHeader title="Employee balances" subtitle="View and adjust any employee's leave balance." />
      <div className="row g-4">
        <div className="col-md-4">
          <EmployeePicker selectedId={selectedId} onSelect={(id) => setParams({ user: String(id) })} />
        </div>
        <div className="col-md-8">
          {selectedId ? (
            <EmployeeBalances key={selectedId} userId={selectedId} />
          ) : (
            <Panel>
              <div className="app-tile text-center text-body-secondary py-5">
                <i className="bi bi-person-badge fs-2 d-block mb-2" aria-hidden="true" />
                Select an employee to see and adjust their balances.
              </div>
            </Panel>
          )}
        </div>
      </div>
    </>
  )
}
