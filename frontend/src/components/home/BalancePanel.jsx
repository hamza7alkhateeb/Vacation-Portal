import { useState } from 'react'
import { Link } from 'react-router-dom'
import { leavesApi } from '../../api.js'
import { useAsync } from '../../hooks/useAsync.js'
import { leaveTypeIcon } from '../../utils/format.js'
import { ErrorAlert, Spinner, YearPicker } from '../ui.jsx'

function BalanceTile({ icon, name, value, total, unit = 'Days' }) {
  return (
    <div className="app-tile h-100 d-flex align-items-start gap-3">
      <i className={`bi ${icon} fs-4 text-primary`} aria-hidden="true" />
      <div className="min-w-0">
        <div className="small text-body-secondary text-truncate">{name}</div>
        <div className="fs-4 fw-semibold lh-sm">
          {value}
          {total !== undefined && <span className="fs-6 fw-normal text-body-secondary"> / {total}</span>}
        </div>
        <div className="small text-body-secondary">{unit}</div>
      </div>
    </div>
  )
}

// "Your Time Off Balance": remaining days per leave type for a year (BR-50).
export default function BalancePanel() {
  const [currentYear] = useState(() => new Date().getFullYear())
  const [year, setYear] = useState(currentYear)
  const { data, error, loading } = useAsync(
    () => Promise.all([leavesApi.balances(year), leavesApi.types()]),
    [year],
  )
  const [balances, types] = data ?? [null, []]
  const noBalanceTypes = types.filter((t) => t.annual_allowance === null)

  return (
    <section className="app-panel">
      <div className="d-flex align-items-center justify-content-between mb-3">
        <h2 className="app-panel-title">Your Time Off Balance</h2>
        <Link to="/requests/new" className="fw-semibold small text-decoration-none">
          Request a Leave
        </Link>
      </div>
      <div className="d-flex align-items-center justify-content-between mb-3">
        <span className="small text-body-secondary">Balance for</span>
        <YearPicker value={year} onChange={setYear} years={[currentYear - 1, currentYear, currentYear + 1]} />
      </div>

      <ErrorAlert error={error} />
      {loading && !balances ? (
        <Spinner />
      ) : (
        <div className="row g-2">
          {balances?.map((b) => (
            <div key={b.leave_type.id} className="col-6">
              <BalanceTile
                icon={leaveTypeIcon(b.leave_type.code)}
                name={b.leave_type.name}
                value={Number(b.remaining)}
                total={Number(b.allowance) + Number(b.adjustments)}
              />
            </div>
          ))}
          {noBalanceTypes.map((t) => (
            <div key={t.id} className="col-6">
              <BalanceTile icon={leaveTypeIcon(t.code)} name={t.name} value="No limit" unit="No annual balance" />
            </div>
          ))}
        </div>
      )}
    </section>
  )
}
