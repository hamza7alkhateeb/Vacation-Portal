import { useState } from 'react'
import { leavesApi } from '../api.js'
import { todayISO } from '../utils/format.js'
import { ErrorAlert } from './ui.jsx'

/**
 * Create or edit a Draft, and optionally submit it.
 * The server runs the real validation (§8) on submit; the checks here are only hints.
 *
 * @param types     leave types from /api/leaves/types/
 * @param initial   existing draft to edit, or undefined for a new request
 * @param onSaved   (request) => void, after a successful save or submit
 */
export default function RequestForm({ types, initial, onSaved, onCancel }) {
  const [form, setForm] = useState(() => ({
    leave_type: initial?.leave_type ?? types[0]?.id ?? '',
    start_date: initial?.start_date ?? '',
    end_date: initial?.end_date ?? '',
    half_day: initial?.half_day ?? false,
    reason: initial?.reason ?? '',
  }))
  // Once a new request has been created, later saves update it instead of creating another.
  const [requestId, setRequestId] = useState(initial?.id ?? null)
  const [busy, setBusy] = useState(null) // 'draft' | 'submit'
  const [error, setError] = useState(null)
  const [draftSaved, setDraftSaved] = useState(false)

  const leaveType = types.find((t) => t.id === Number(form.leave_type))
  const singleDay = form.start_date && form.start_date === form.end_date
  // BR-66 hint: past dates only for types that allow them (Sick).
  const minDate = leaveType?.allows_past_dates ? undefined : todayISO()

  function update(field, value) {
    setForm((f) => {
      const next = { ...f, [field]: value }
      if (field === 'start_date' && (!f.end_date || f.end_date < value)) next.end_date = value
      // BR-31: half-day only on a single-day request.
      if (next.start_date !== next.end_date) next.half_day = false
      return next
    })
  }

  async function save(andSubmit) {
    setBusy(andSubmit ? 'submit' : 'draft')
    setError(null)
    setDraftSaved(false)
    const body = { ...form, leave_type: Number(form.leave_type) }
    try {
      let saved = requestId
        ? await leavesApi.updateRequest(requestId, body)
        : await leavesApi.createRequest(body)
      setRequestId(saved.id)
      if (andSubmit) {
        try {
          saved = await leavesApi.transition(saved.id, 'submit')
        } catch (err) {
          // The draft is saved; show why submitting failed so the user can fix it.
          setDraftSaved(true)
          setError(err)
          return
        }
      }
      onSaved(saved)
    } catch (err) {
      setError(err)
    } finally {
      setBusy(null)
    }
  }

  const missing = !form.leave_type || !form.start_date || !form.end_date

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault()
        save(true)
      }}
      noValidate
    >
      {draftSaved && (
        <div className="alert alert-info py-2">Your draft was saved, but it could not be submitted yet:</div>
      )}
      <ErrorAlert error={error} />

      <div className="mb-3">
        <label htmlFor="leave_type" className="form-label">
          Leave type
        </label>
        <select
          id="leave_type"
          className="form-select"
          value={form.leave_type}
          onChange={(e) => update('leave_type', e.target.value)}
          required
        >
          {types.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
              {t.annual_allowance ? ` (${Number(t.annual_allowance)} days / year)` : ''}
            </option>
          ))}
        </select>
        {leaveType?.allows_past_dates && (
          <div className="form-text">{leaveType.name} leave can be requested for past dates.</div>
        )}
      </div>

      <div className="row g-3 mb-3">
        <div className="col-sm-6">
          <label htmlFor="start_date" className="form-label">
            Start date
          </label>
          <input
            id="start_date"
            type="date"
            className="form-control"
            min={minDate}
            value={form.start_date}
            onChange={(e) => update('start_date', e.target.value)}
            required
          />
        </div>
        <div className="col-sm-6">
          <label htmlFor="end_date" className="form-label">
            End date
          </label>
          <input
            id="end_date"
            type="date"
            className="form-control"
            min={form.start_date || minDate}
            value={form.end_date}
            onChange={(e) => update('end_date', e.target.value)}
            required
          />
        </div>
      </div>

      <div className="form-check mb-3">
        <input
          id="half_day"
          type="checkbox"
          className="form-check-input"
          checked={form.half_day}
          disabled={!singleDay}
          onChange={(e) => update('half_day', e.target.checked)}
        />
        <label htmlFor="half_day" className="form-check-label">
          Half day (counts as 0.5 days)
        </label>
        {!singleDay && <div className="form-text">Only available when start and end date are the same.</div>}
      </div>

      <div className="mb-4">
        <label htmlFor="reason" className="form-label">
          Reason <span className="text-body-secondary">(optional)</span>
        </label>
        <textarea
          id="reason"
          className="form-control"
          rows={3}
          value={form.reason}
          onChange={(e) => update('reason', e.target.value)}
        />
        <div className="form-text">Weekends and public holidays are not counted.</div>
      </div>

      <div className="d-flex flex-wrap gap-2">
        <button type="submit" className="btn btn-primary" disabled={busy !== null || missing}>
          {busy === 'submit' ? 'Submitting…' : 'Submit request'}
        </button>
        <button type="button" className="btn btn-outline-secondary" disabled={busy !== null || missing} onClick={() => save(false)}>
          {busy === 'draft' ? 'Saving…' : 'Save as draft'}
        </button>
        {onCancel && (
          <button type="button" className="btn btn-link text-body-secondary ms-auto" onClick={onCancel}>
            Back
          </button>
        )}
      </div>
    </form>
  )
}
