// Thin fetch wrapper for the Django API.
// Auth is a Django session cookie (HttpOnly), so every request sends credentials,
// and unsafe methods send the CSRF token in the X-CSRFToken header.

const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8002'
const SAFE_METHODS = ['GET', 'HEAD', 'OPTIONS']

// Must match the backend's default page size (config/pagination.py).
export const PAGE_SIZE = 20

let csrfToken = null

function fieldLabel(field) {
  const text = field.replace(/_/g, ' ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export class ApiError extends Error {
  constructor(status, data) {
    const messages = ApiError.messagesFrom(data)
    super(messages[0] ?? `Request failed (${status})`)
    this.status = status
    this.data = data
    this.messages = messages.length ? messages : [this.message]
  }

  // DRF errors look like {detail: "..."}, {field: ["..."]} or, for leave rules,
  // {non_field_errors: [{message: "...", code: "BR-64"}]}.
  static messagesFrom(data) {
    if (!data || typeof data !== 'object') return []
    if (typeof data.detail === 'string') return [data.detail]
    const out = []
    for (const [field, value] of Object.entries(data)) {
      for (const item of [value].flat()) {
        const msg = typeof item === 'string' ? item : item?.message
        if (!msg) continue
        out.push(field === 'non_field_errors' ? msg : `${fieldLabel(field)}: ${msg}`)
      }
    }
    return out
  }
}

export function setCsrfToken(token) {
  csrfToken = token
}

async function ensureCsrfToken() {
  if (!csrfToken) {
    const data = await request('/api/auth/csrf/')
    csrfToken = data.csrfToken
  }
  return csrfToken
}

function query(params = {}) {
  const entries = Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== '')
  const qs = new URLSearchParams(entries).toString()
  return qs ? `?${qs}` : ''
}

export async function request(path, { method = 'GET', body } = {}) {
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (!SAFE_METHODS.includes(method)) headers['X-CSRFToken'] = await ensureCsrfToken()

  const res = await fetch(`${API_URL}${path}`, {
    method,
    headers,
    credentials: 'include',
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })

  const data = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, data)
  return data
}

export const authApi = {
  me: () => request('/api/auth/me/'),
  login: (username, password) =>
    request('/api/auth/login/', { method: 'POST', body: { username, password } }),
  logout: () => request('/api/auth/logout/', { method: 'POST' }),
  // HR Admin only. params: {search, id, page} → paginated users
  users: (params) => request(`/api/auth/users/${query({ page_size: PAGE_SIZE, ...params })}`),
  teams: () => request('/api/auth/teams/'),
}

const REQUESTS = '/api/leaves/requests/'

export const leavesApi = {
  types: () => request('/api/leaves/types/'),
  // `user` (HR Admin only) views someone else's balances.
  balances: (year, user) => request(`/api/leaves/balances/${query({ year, user })}`),

  // Public holidays: everyone reads, HR Admin adds (BR-80). Never edited (BR-81).
  holidays: (year) => request(`/api/leaves/holidays/${query({ year, page_size: 100 })}`),
  addHoliday: (body) => request('/api/leaves/holidays/', { method: 'POST', body }),

  // HR balance adjustments (BR-54). params: {user, year, leave_type, page}
  adjustments: (params) => request(`/api/leaves/adjustments/${query({ page_size: PAGE_SIZE, ...params })}`),
  addAdjustment: (body) => request('/api/leaves/adjustments/', { method: 'POST', body }),

  // Team calendar (§11): approved leave only, with leave type but never the reason (BR-92).
  calendar: (start, end, team) => request(`/api/leaves/calendar/${query({ start, end, team })}`),

  // params: {scope: 'mine'|'team', status, page, page_size} → {count, next, previous, results}
  listRequests: (params) => request(`${REQUESTS}${query({ page_size: PAGE_SIZE, ...params })}`),
  getRequest: (id) => request(`${REQUESTS}${id}/`),
  createRequest: (body) => request(REQUESTS, { method: 'POST', body }),
  updateRequest: (id, body) => request(`${REQUESTS}${id}/`, { method: 'PATCH', body }),
  deleteRequest: (id) => request(`${REQUESTS}${id}/`, { method: 'DELETE' }),
  // action: 'submit' | 'approve' | 'reject' | 'cancel'. Returns the updated request.
  transition: (id, action, comment = '') =>
    request(`${REQUESTS}${id}/${action}/`, { method: 'POST', body: { comment } }),
}
