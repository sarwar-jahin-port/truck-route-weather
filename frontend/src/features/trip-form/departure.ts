const STEP_MS = 15 * 60_000

/** The next quarter hour on the clocks of that place, as the date and time field writes it. */
export function nextDeparture(timeZone: string, now: Date): string {
  const moment = new Date(Math.ceil(now.getTime() / STEP_MS) * STEP_MS)
  // Swedish dates have the form 2026-12-27 06:00.
  return moment
    .toLocaleString('sv-SE', { timeZone, dateStyle: 'short', timeStyle: 'short' })
    .replace(' ', 'T')
}

/** Such as "Sat, Dec 27, 6:00 AM", without converting between time zones. */
export function formatLocal(local: string): string {
  return new Date(`${local}Z`).toLocaleString('en-US', {
    timeZone: 'UTC',
    weekday: 'short',
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}
