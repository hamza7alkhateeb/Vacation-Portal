import { leaveTypeIcon } from '../utils/format.js'

// One leave type's balance for a year: remaining = allowance + adjustments − used (BR-50).
export default function BalanceCard({ balance }) {
  const total = Number(balance.allowance) + Number(balance.adjustments)
  const used = Number(balance.used)
  const remaining = Number(balance.remaining)
  const adjustments = Number(balance.adjustments)
  const pct = total > 0 ? Math.min(100, (used / total) * 100) : 0

  return (
    <div className="app-tile h-100">
      <div>
        <h2 className="h6 text-body-secondary mb-1">
          <i className={`bi ${leaveTypeIcon(balance.leave_type.code)} text-primary me-2`} aria-hidden="true" />
          {balance.leave_type.name}
        </h2>
        <p className="display-6 mb-0">
          {remaining}
          <span className="fs-6 text-body-secondary"> days left</span>
        </p>
        <div
          className="progress my-3"
          role="progressbar"
          aria-label={`${balance.leave_type.name} used`}
          aria-valuenow={used}
          aria-valuemin={0}
          aria-valuemax={total}
          style={{ height: 6 }}
        >
          <div className="progress-bar" style={{ width: `${pct}%` }} />
        </div>
        <dl className="row small mb-0">
          <dt className="col-7 fw-normal text-body-secondary">Annual allowance</dt>
          <dd className="col-5 text-end mb-1">{Number(balance.allowance)}</dd>
          {adjustments !== 0 && (
            <>
              <dt className="col-7 fw-normal text-body-secondary">HR adjustments</dt>
              <dd className="col-5 text-end mb-1">
                {adjustments > 0 ? '+' : ''}
                {adjustments}
              </dd>
            </>
          )}
          <dt className="col-7 fw-normal text-body-secondary">Used (approved)</dt>
          <dd className="col-5 text-end mb-0">{used}</dd>
        </dl>
      </div>
    </div>
  )
}
