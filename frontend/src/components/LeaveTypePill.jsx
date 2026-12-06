import { leaveTypeBadge, leaveTypeIcon } from '../utils/format.js'

export default function LeaveTypePill({ code, name }) {
  return (
    <span className={`badge rounded-pill fw-medium ${leaveTypeBadge(code)}`}>
      <i className={`bi ${leaveTypeIcon(code)} me-1`} aria-hidden="true" />
      {name}
    </span>
  )
}
