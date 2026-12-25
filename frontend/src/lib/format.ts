export function formatMiles(miles: number): string {
  if (miles > 0 && miles < 1) return 'under 1 mi'
  return `${Math.round(miles).toLocaleString('en-US')} mi`
}

export function formatDuration(seconds: number): string {
  const total = Math.round(seconds / 60)
  const hours = Math.floor(total / 60)
  const minutes = total % 60
  if (!hours) return `${String(minutes)} min`
  return minutes ? `${String(hours)} h ${String(minutes)} min` : `${String(hours)} h`
}

/** Such as "Sat 2:35 PM", on the clocks of that place. */
export function formatTime(moment: string, timeZone: string): string {
  return new Date(moment)
    .toLocaleString('en-US', { timeZone, weekday: 'short', hour: 'numeric', minute: '2-digit' })
    .replace(',', '')
}

/** Such as "PST". */
export function zoneName(moment: string, timeZone: string): string {
  const parts = new Intl.DateTimeFormat('en-US', { timeZone, timeZoneName: 'short' })
  return (
    parts.formatToParts(new Date(moment)).find((part) => part.type === 'timeZoneName')?.value ?? ''
  )
}

/** Shows "Trace" for amounts that would round to a misleading zero. */
export function formatInches(perHour: number | null): string {
  if (perHour === null) return 'Unknown'
  if (perHour === 0) return 'None'
  return perHour < 0.01 ? 'Trace' : `${perHour.toFixed(2)} in/h`
}

const COMPASS = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'] as const

export function formatWind(mph: number | null, fromDegrees: number | null): string {
  if (mph === null) return 'Unknown'
  const speed = `${String(Math.round(mph))} mph`
  if (fromDegrees === null || Math.round(mph) === 0) return speed
  return `${speed} from ${COMPASS[Math.round(fromDegrees / 45) % 8] ?? ''}`
}

export function formatAge(moment: string, now: Date): string {
  const minutes = Math.max(0, Math.round((now.getTime() - new Date(moment).getTime()) / 60_000))
  return minutes < 60 ? `${String(minutes)} min` : `${String(Math.round(minutes / 60))} h`
}
