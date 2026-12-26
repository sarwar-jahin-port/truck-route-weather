import type { Level } from '../api/types'
import { LEVELS } from './risk'

/** The letter is only for the eye. The name next to it is what gets read out. */
export function LevelBadge({ level }: { level: Level }) {
  const { letter, color, textColor } = LEVELS[level]
  return (
    <span
      className="level-badge"
      aria-hidden="true"
      style={{ background: color, color: textColor }}
    >
      {letter}
    </span>
  )
}
