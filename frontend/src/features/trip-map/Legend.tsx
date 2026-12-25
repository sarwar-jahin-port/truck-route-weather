import { LevelBadge } from '../../lib/LevelBadge'
import { LEVEL_ORDER, LEVELS } from '../../lib/risk'

export function Legend() {
  return (
    <ul className="legend" aria-label="Risk levels">
      {LEVEL_ORDER.map((level) => (
        <li key={level}>
          <LevelBadge level={level} />
          {LEVELS[level].name}
        </li>
      ))}
    </ul>
  )
}
