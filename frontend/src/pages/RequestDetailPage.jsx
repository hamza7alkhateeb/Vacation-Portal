import { Link, useNavigate, useParams } from 'react-router-dom'
import { leavesApi } from '../api.js'
import { useAuth } from '../auth/AuthContext.js'
import Avatar from '../components/Avatar.jsx'
import LeaveTypePill from '../components/LeaveTypePill.jsx'
import RequestActions from '../components/RequestActions.jsx'
import { ErrorAlert, PageHeader, Panel, Spinner, StatusBadge } from '../components/ui.jsx'
import { useAsync } from '../hooks/useAsync.js'
import { STATUS, formatDate, formatDateTime, formatDays, personName } from '../utils/format.js'

function History({ transitions }) {
  if (transitions.length === 0) {
    return <p className="text-body-secondary small mb-0">Not submitted yet.</p>
  }
  return (
    <ol className="list-unstyled mb-0">
      {transitions.map((t, i) => (
        <li key={i} className="d-flex gap-3 pb-3">
          <span
            className="flex-shrink-0 rounded-circle mt-1"
            style={{ width: 10, height: 10, background: 'var(--app-accent)' }}
            aria-hidden="true"
          />
          <div>
            <div className="fw-semibold">
              {STATUS[t.to_status]?.label ?? t.to_status}
              <span className="fw-normal text-body-secondary"> by {personName(t.actor)}</span>
            </div>
            <div className="small text-body-secondary">{formatDateTime(t.created_at)}</div>
            {t.comment && <div className="fst-italic mt-1">“{t.comment}”</div>}
          </div>
        </li>
      ))}
    </ol>
  )
}

export default function RequestDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const navigate = useNavigate()
  const { data: request, error, loading, setData } = useAsync(() => leavesApi.getRequest(id), [id])

  if (loading && !request) return <Spinner />
  if (error) {
    return (
      <>
        <ErrorAlert error={error.status === 404 ? new Error('Request not found.') : error} />
        <Link to="/requests">Back to my requests</Link>
      </>
    )
  }

  const isOwner = request.owner.id === user.id

  function handleDone(updated, action) {
    if (action === 'delete') navigate('/requests', { replace: true })
    else setData(updated)
  }

  return (
    <div className="row justify-content-center">
      <div className="col-xl-10">
        <PageHeader
          back={
            <Link to={isOwner ? '/requests' : '/approvals'} className="small fw-semibold text-decoration-none d-inline-block mb-2">
              <i className="bi bi-arrow-left me-1" aria-hidden="true" />
              {isOwner ? 'My requests' : 'Approvals'}
            </Link>
          }
          title={
            <span className="d-inline-flex flex-wrap align-items-center gap-2">
              {request.leave_type_name} leave <StatusBadge status={request.status} />
            </span>
          }
        />

        <div className="row g-4">
          <div className="col-lg-7">
            <Panel title="Details">
              <div className="app-tile mb-3">
                {!isOwner && (
                  <div className="d-flex align-items-center gap-3 mb-3 pb-3 border-bottom">
                    <Avatar user={request.owner} size={40} />
                    <div>
                      <div className="fw-semibold">{personName(request.owner)}</div>
                      <small className="text-body-secondary">{request.owner.username}</small>
                    </div>
                  </div>
                )}
                <dl className="row mb-0">
                  <dt className="col-sm-4 fw-normal text-body-secondary">Leave type</dt>
                  <dd className="col-sm-8">
                    <LeaveTypePill code={request.leave_type_code} name={request.leave_type_name} />
                  </dd>
                  <dt className="col-sm-4 fw-normal text-body-secondary">From</dt>
                  <dd className="col-sm-8">{formatDate(request.start_date)}</dd>
                  <dt className="col-sm-4 fw-normal text-body-secondary">To</dt>
                  <dd className="col-sm-8">{formatDate(request.end_date)}</dd>
                  <dt className="col-sm-4 fw-normal text-body-secondary">Length</dt>
                  <dd className="col-sm-8">
                    <span className="fw-semibold">{formatDays(request.days)}</span>
                    {request.half_day && <span className="badge rounded-pill text-bg-info ms-2">Half day</span>}
                    {request.days === null && (
                      <div className="form-text">Dates contain no working days; fix them before submitting.</div>
                    )}
                  </dd>
                  <dt className="col-sm-4 fw-normal text-body-secondary">Reason</dt>
                  <dd className="col-sm-8 mb-0" style={{ whiteSpace: 'pre-wrap' }}>
                    {request.reason || <span className="text-body-secondary">—</span>}
                  </dd>
                </dl>
              </div>
              <RequestActions request={request} onDone={handleDone} size="md" />
            </Panel>
          </div>

          <div className="col-lg-5">
            <Panel title="History">
              <div className="app-tile">
                <History transitions={request.transitions} />
              </div>
            </Panel>
          </div>
        </div>
      </div>
    </div>
  )
}
