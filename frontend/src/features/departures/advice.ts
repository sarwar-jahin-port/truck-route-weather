import type { Departure, Plan } from '../../api/types'

/** The option to suggest first, or 0 when waiting does not help. */
export function suggested({
  first_without_severe: first,
  lowest_risk: lowest,
}: Plan['departures']) {
  // An earlier departure is more useful than a slightly calmer one.
  return first || lowest
}

/** Such as "4 h later". */
export function describeWait(from: Departure, to: Departure): string {
  const hours = Math.round((Date.parse(to.departure) - Date.parse(from.departure)) / 3_600_000)
  return hours ? `${String(hours)} h later` : 'Your time'
}

/**
 * The most important difference, such as "High risk miles drop from 50 to 0". Empty when no kind
 * of dangerous mile clearly drops.
 */
export function describeGain(from: Departure, to: Departure): string {
  const [before, after] = [from.miles_by_level, to.miles_by_level]
  const hasUnknown = before.unknown + after.unknown > 0
  // Unknown counts as Severe, as in the ranking.
  const kinds = [
    ['No Travel', before.no_travel, after.no_travel],
    [
      hasUnknown ? 'Severe or Unknown' : 'Severe',
      before.severe + before.unknown,
      after.severe + after.unknown,
    ],
    ['High risk', before.high, after.high],
  ] as const
  const kind = kinds.find(([, a, b]) => Math.round(a) !== Math.round(b))
  if (!kind || kind[1] < kind[2]) return ''
  return `${kind[0]} miles drop from ${miles(kind[1])} to ${miles(kind[2])}`
}

const miles = (value: number) => Math.round(value).toLocaleString('en-US')
