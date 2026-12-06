// Round initial-letter avatar (no photos are stored).
export default function Avatar({ user, size = 36 }) {
  const initial = (user?.first_name || user?.username || '?').charAt(0).toUpperCase()
  return (
    <span
      className="app-icon-circle bg-primary-subtle text-primary-emphasis fw-semibold"
      style={{ width: size, height: size, fontSize: size * 0.42 }}
      aria-hidden="true"
    >
      {initial}
    </span>
  )
}
