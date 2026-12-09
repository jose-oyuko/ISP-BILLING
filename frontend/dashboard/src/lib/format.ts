/** Times are stored in UTC and shown in East Africa Time. */
const dateTime = new Intl.DateTimeFormat('en-KE', {
  timeZone: 'Africa/Nairobi',
  day: 'numeric',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
  hour12: false,
})

const date = new Intl.DateTimeFormat('en-KE', {
  timeZone: 'Africa/Nairobi',
  day: 'numeric',
  month: 'short',
  year: 'numeric',
})

export function formatDateTime(iso: string | null | undefined): string {
  return iso ? dateTime.format(new Date(iso)) : '—'
}

export function formatDate(iso: string | null | undefined): string {
  return iso ? date.format(new Date(iso)) : '—'
}

/** The start of a calendar day (YYYY-MM-DD) in Nairobi, as an ISO time the API accepts. */
export function startOfDayEat(day: string): string {
  return `${day}T00:00:00+03:00`
}

/** The start of the day after `day`, for an exclusive "until". */
export function startOfNextDayEat(day: string): string {
  const next = new Date(`${day}T00:00:00Z`)
  next.setUTCDate(next.getUTCDate() + 1)
  return startOfDayEat(next.toISOString().slice(0, 10))
}
