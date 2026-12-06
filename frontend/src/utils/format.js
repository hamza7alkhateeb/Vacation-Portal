// Dates from the API are plain calendar dates "YYYY-MM-DD" (BR-70). Never pass them
// to `new Date(str)`: that parses as UTC midnight and can shift the day.

function parseDate(iso) {
  const [y, m, d] = iso.split('-').map(Number)
  return new Date(y, m - 1, d)
}

const pad = (n) => String(n).padStart(2, '0')

export function todayISO() {
  const t = new Date()
  return `${t.getFullYear()}-${pad(t.getMonth() + 1)}-${pad(t.getDate())}`
}

export function formatDate(iso) {
  if (!iso) return ''
  return parseDate(iso).toLocaleDateString(undefined, {
    weekday: 'short',
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  })
}

export function formatDateRange(start, end) {
  return start === end ? formatDate(start) : `${formatDate(start)} → ${formatDate(end)}`
}

export function formatDateTime(isoDateTime) {
  return new Date(isoDateTime).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

export function formatDays(days) {
  if (days === null || days === undefined) return '—'
  const n = Number(days)
  return `${n} ${n === 1 ? 'day' : 'days'}`
}

export function personName(user) {
  if (!user) return 'Unknown'
  const full = [user.first_name, user.last_name].filter(Boolean).join(' ')
  return full || user.username
}

export const STATUS = {
  DRAFT: { label: 'Draft', badge: 'text-bg-secondary' },
  PENDING: { label: 'Pending', badge: 'text-bg-warning' },
  APPROVED: { label: 'Approved', badge: 'text-bg-success' },
  REJECTED: { label: 'Rejected', badge: 'text-bg-danger' },
  CANCELLED: { label: 'Cancelled', badge: 'text-bg-light border' },
}

export const ROLE_LABELS = {
  EMPLOYEE: 'Employee',
  MANAGER: 'Manager',
  HR_ADMIN: 'HR Admin',
}

export function canApprove(user) {
  return user?.role === 'MANAGER' || user?.role === 'HR_ADMIN'
}

export function isHrAdmin(user) {
  return user?.role === 'HR_ADMIN'
}

export function isoDate(y, m, d) {
  return `${y}-${pad(m)}-${pad(d)}`
}

// The API sends weekend days as Python weekday numbers (Mon=0 … Sun=6, BR-21);
// JS Date.getDay() uses Sun=0 … Sat=6.
export function pythonToJsWeekday(day) {
  return (day + 1) % 7
}

export function formatSignedDays(amount) {
  const n = Number(amount)
  return `${n > 0 ? '+' : ''}${n}`
}

// Every day of a month: [{iso: 'YYYY-MM-DD', day: 1…31, weekday: 0 (Sun) … 6 (Sat)}]
export function daysOfMonth(year, month) {
  const count = new Date(year, month, 0).getDate()
  return Array.from({ length: count }, (_, i) => ({
    iso: isoDate(year, month, i + 1),
    day: i + 1,
    weekday: new Date(year, month - 1, i + 1).getDay(),
  }))
}

export function formatMonth(year, month) {
  return new Date(year, month - 1, 1).toLocaleDateString(undefined, { month: 'long', year: 'numeric' })
}

export function shiftMonth(year, month, delta) {
  const d = new Date(year, month - 1 + delta, 1)
  return { year: d.getFullYear(), month: d.getMonth() + 1 }
}

export function weekdayInitial(weekday) {
  return ['S', 'M', 'T', 'W', 'T', 'F', 'S'][weekday]
}

// 'YYYY-MM-DD' + n calendar days → 'YYYY-MM-DD' (local dates, no time zone shift).
export function addDaysISO(iso, n) {
  const [y, m, d] = iso.split('-').map(Number)
  const date = new Date(y, m - 1, d + n)
  return isoDate(date.getFullYear(), date.getMonth() + 1, date.getDate())
}

// Pill style + icon per leave type code (Who's off, tasks). Unknown/new types fall back to grey.
// LEAVE is the masked private type sent by the API (BR-92).
export const LEAVE_TYPE_BADGE = {
  ANNUAL: 'pill-annual',
  SICK: 'pill-sick',
  UNPAID: 'pill-unpaid',
  LEAVE: 'pill-other',
}

const LEAVE_TYPE_ICON = {
  ANNUAL: 'bi-airplane',
  SICK: 'bi-heart-pulse',
  UNPAID: 'bi-wallet2',
}

export function leaveTypeBadge(code) {
  return LEAVE_TYPE_BADGE[code] ?? 'pill-other'
}

export function leaveTypeIcon(code) {
  return LEAVE_TYPE_ICON[code] ?? 'bi-calendar-event'
}
