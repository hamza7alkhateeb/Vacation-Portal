import { STATUS } from '../utils/format.js'

// Tabs for filtering a request list by status. value '' means "all".
export default function StatusFilter({ value, onChange, statuses = Object.keys(STATUS), allLabel = 'All' }) {
  const options = [['', allLabel], ...statuses.map((s) => [s, STATUS[s].label])]
  return (
    <ul className="nav nav-pills app-filter flex-nowrap overflow-auto small mb-3">
      {options.map(([status, label]) => (
        <li key={status || 'all'} className="nav-item">
          <button
            type="button"
            className={`nav-link py-1 ${value === status ? 'active' : ''}`}
            onClick={() => onChange(status)}
          >
            {label}
          </button>
        </li>
      ))}
    </ul>
  )
}
