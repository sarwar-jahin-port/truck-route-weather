import type { Checkpoint, Level, Route } from '../api/types'

interface LevelStyle {
  name: string
  /** Shown with the colour, so that colour is never the only sign. */
  letter: string
  color: string
  textColor: string
}

/**
 * The one risk scale for the map, cards and legend. It goes from blue through yellow to dark red,
 * so it stays readable with the common kinds of colour blindness.
 */
export const LEVELS: Record<Level, LevelStyle> = {
  low: { name: 'Low', letter: 'L', color: '#2f6fb5', textColor: '#ffffff' },
  moderate: { name: 'Moderate', letter: 'M', color: '#f3c33c', textColor: '#14211c' },
  high: { name: 'High', letter: 'H', color: '#e87a1d', textColor: '#14211c' },
  severe: { name: 'Severe', letter: 'S', color: '#c22d1f', textColor: '#ffffff' },
  no_travel: { name: 'No Travel', letter: 'X', color: '#3d0f2b', textColor: '#ffffff' },
  unknown: { name: 'Unknown', letter: '?', color: '#667278', textColor: '#ffffff' },
}

export const LEVEL_ORDER: readonly Level[] = [
  'low',
  'moderate',
  'high',
  'severe',
  'no_travel',
  'unknown',
]

export interface Stretch {
  level: Level
  fromMile: number
  toMile: number
}

/**
 * The road as stretches of one level. Each checkpoint stands for the road halfway to its
 * neighbours, which is how the API counts the miles at each level.
 */
export function stretchesOf(route: Route): Stretch[] {
  const stretches: Stretch[] = []
  route.checkpoints.forEach((checkpoint, index) => {
    const before = route.checkpoints[index - 1]
    const after = route.checkpoints[index + 1]
    const fromMile = before ? (before.mile + checkpoint.mile) / 2 : 0
    const toMile = after ? (checkpoint.mile + after.mile) / 2 : route.distance_miles
    const last = stretches.at(-1)
    if (last?.level === checkpoint.level) last.toMile = toMile
    else stretches.push({ level: checkpoint.level, fromMile, toMile })
  })
  return stretches
}

/** Such as "Wind and snow", or an empty string when nothing raised the level. */
export function describeCauses({ causes }: Checkpoint): string {
  const text = causes.map((cause) => (cause === 'load' ? 'load in wind' : cause)).join(' and ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export interface Worst {
  index: number
  checkpoint: Checkpoint
  /** Such as "snow", or an empty string. */
  cause: string
}

/** The first checkpoint at the route's highest level. Null when every level is Low or Unknown. */
export function worstCheckpoint({ checkpoints }: Route): Worst | null {
  const rank = ({ level }: Checkpoint) => (level === 'unknown' ? 0 : LEVEL_ORDER.indexOf(level))
  const index = checkpoints.findIndex(
    (checkpoint) => rank(checkpoint) === Math.max(...checkpoints.map(rank)),
  )
  const checkpoint = checkpoints[index]
  if (!checkpoint || rank(checkpoint) === 0) return null
  return { index, checkpoint, cause: describeCauses(checkpoint).toLowerCase() }
}
