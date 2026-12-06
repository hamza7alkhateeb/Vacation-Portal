import { useState } from 'react'
import { Link } from 'react-router-dom'
import { leavesApi } from '../api.js'
import { formatDateRange } from '../utils/format.js'
import { ErrorAlert, Modal } from './ui.jsx'

// Buttons come from the server's `allowed_actions`, so the UI never offers an action
// the API would refuse. The API still checks every action itself (BR-05).
const ACTIONS = {
  submit: { label: 'Submit', variant: 'btn-primary' },
  approve: {
    label: 'Approve',
    variant: 'btn-success',
    confirm: { title: 'Approve request', comment: 'optional', button: 'btn-success' },
  },
  reject: {
    label: 'Reject',
    variant: 'btn-outline-danger',
    // BR-43: a rejection requires a comment.
    confirm: { title: 'Reject request', comment: 'required', button: 'btn-danger' },
  },
  cancel: {
    label: 'Cancel request',
    variant: 'btn-outline-secondary',
    confirm: { title: 'Cancel request', comment: 'optional', button: 'btn-danger', confirmLabel: 'Cancel request' },
  },
  delete: {
    label: 'Delete',
    variant: 'btn-outline-danger',
    confirm: { title: 'Delete draft', button: 'btn-danger', text: 'This draft will be deleted permanently.' },
  },
}

const ORDER = ['edit', 'submit', 'approve', 'reject', 'cancel', 'delete']

/**
 * @param request   leave request from the API
 * @param onDone    called after a successful action: (updatedRequest | null, action)
 * @param only      optional list of actions to show (e.g. approvals inbox shows approve/reject)
 */
export default function RequestActions({ request, onDone, only, size = 'sm' }) {
  const [pending, setPending] = useState(null) // action awaiting confirmation
  const [comment, setComment] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)

  const actions = ORDER.filter((a) => request.allowed_actions.includes(a) && (!only || only.includes(a)))
  if (actions.length === 0) return null

  async function run(action) {
    setBusy(true)
    setError(null)
    try {
      if (action === 'delete') {
        await leavesApi.deleteRequest(request.id)
        onDone?.(null, action)
      } else {
        const updated = await leavesApi.transition(request.id, action, comment.trim())
        onDone?.(updated, action)
      }
      setPending(null)
      setComment('')
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  function start(action) {
    setError(null)
    if (ACTIONS[action].confirm) {
      setComment('')
      setPending(action)
    } else {
      run(action)
    }
  }

  const confirm = pending && ACTIONS[pending].confirm
  const commentMissing = confirm?.comment === 'required' && !comment.trim()

  return (
    <>
      <div className="d-flex flex-wrap gap-1">
        {actions.map((action) =>
          action === 'edit' ? (
            <Link key={action} to={`/requests/${request.id}/edit`} className={`btn btn-${size} btn-outline-primary`}>
              Edit
            </Link>
          ) : (
            <button
              key={action}
              type="button"
              className={`btn btn-${size} ${ACTIONS[action].variant}`}
              disabled={busy}
              onClick={() => start(action)}
            >
              {ACTIONS[action].label}
            </button>
          ),
        )}
      </div>
      {!pending && <ErrorAlert error={error} className="mt-2 mb-0 py-2 small" />}

      {pending && (
        <Modal
          title={confirm.title}
          onClose={() => !busy && setPending(null)}
          footer={
            <>
              <button type="button" className="btn btn-outline-secondary" disabled={busy} onClick={() => setPending(null)}>
                Back
              </button>
              <button
                type="button"
                className={`btn ${confirm.button}`}
                disabled={busy || commentMissing}
                onClick={() => run(pending)}
              >
                {busy ? 'Working…' : (confirm.confirmLabel ?? ACTIONS[pending].label)}
              </button>
            </>
          }
        >
          <p className="mb-3">
            <strong>{request.leave_type_name}</strong> · {formatDateRange(request.start_date, request.end_date)}
          </p>
          {confirm.text && <p>{confirm.text}</p>}
          {confirm.comment && (
            <div>
              <label htmlFor="action-comment" className="form-label">
                Comment {confirm.comment === 'required' ? <span className="text-danger">(required)</span> : '(optional)'}
              </label>
              <textarea
                id="action-comment"
                className="form-control"
                rows={3}
                autoFocus
                value={comment}
                onChange={(e) => setComment(e.target.value)}
              />
            </div>
          )}
          <ErrorAlert error={error} className="mt-3 mb-0" />
        </Modal>
      )}
    </>
  )
}
