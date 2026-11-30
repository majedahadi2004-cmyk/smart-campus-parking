// Small display helpers shared by every screen.

export function formatClock(value, withSeconds = false) {
  if (!value) return '—'
  return new Intl.DateTimeFormat(undefined, {
    hour: 'numeric',
    minute: '2-digit',
    ...(withSeconds ? { second: '2-digit' } : {}),
  }).format(new Date(value))
}

export function formatDay(value) {
  if (!value) return '—'
  return new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', year: 'numeric' }).format(new Date(value))
}

export function formatDateTime(value) {
  if (!value) return '—'
  return new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }).format(new Date(value))
}

// "2026-06-30" (a Postgres date) → "30 Jun 2026", without time-zone shifts.
export function formatDateOnly(value) {
  if (!value) return '—'
  const [y, m, d] = value.split('-').map(Number)
  return formatDay(new Date(y, m - 1, d))
}

export function monthYear(value) {
  if (!value) return ''
  const [y, m] = value.split('-').map(Number)
  return new Intl.DateTimeFormat(undefined, { month: 'short', year: 'numeric' }).format(new Date(y, m - 1, 1))
}

// Today's date as YYYY-MM-DD in the browser's own time zone.
export function todayLocal() {
  const now = new Date()
  return toDateInput(now)
}

export function toDateInput(date) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`
}

// Value for <input type="datetime-local"> in local time.
export function toDateTimeInput(date) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${toDateInput(date)}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

// Sample rows end their reason with " [sample]"; never show that to users.
export function cleanReason(reason) {
  return (reason || '').replace(/\s*\[sample\]\s*$/i, '')
}

export function percent(confidence) {
  if (confidence === null || confidence === undefined) return '—'
  return `${Math.round(Number(confidence) * 100)}%`
}

// A cleaned plate: letters, digits, single spaces and dashes, 2 to 16 characters.
export const PLATE_PATTERN = /^[A-Z0-9][A-Z0-9 -]{0,14}[A-Z0-9]$/

export function normalizePlate(value) {
  return (value || '').trim().toUpperCase().replace(/\s+/g, ' ')
}

export function roleLabel(role) {
  return { admin: 'Admin', staff: 'Staff', security: 'Security' }[role] || role
}

export function firstName(name) {
  return (name || '').trim().split(/\s+/)[0] || ''
}

// Supabase returns a one-to-one embed as an object, older versions as an array.
export function one(value) {
  return Array.isArray(value) ? value[0] ?? null : value ?? null
}
