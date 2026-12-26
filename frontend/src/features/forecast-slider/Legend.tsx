import type { Legend as Limits } from '../../api/types'
import { LevelBadge } from '../../lib/LevelBadge'
import { LEVEL_ORDER, LEVELS } from '../../lib/risk'
import type { Layer } from './heatmap'

interface Props {
  layer: Layer
  /** Missing until the first plan arrives. */
  limits: Limits | undefined
}

/** Names the colours. For one kind of weather, it also says where each level starts. */
export function Legend({ layer, limits }: Props) {
  const starts =
    limits &&
    {
      risk: undefined,
      wind: { unit: 'mph', ...limits.wind_mph },
      rain: { unit: 'in/h', ...limits.rain_inches_per_hour },
      snow: { unit: 'in/h', ...limits.snow_inches_per_hour },
    }[layer]

  return (
    <>
      {/* A phone has room for the scale, but not for every name. */}
      <p className="legend-scale" aria-hidden="true">
        Low
        {LEVEL_ORDER.filter((level) => level !== 'unknown').map((level) => (
          <i key={level} style={{ background: LEVELS[level].color }} />
        ))}
        No travel
      </p>
      <ul className="legend" aria-label="Risk levels">
        {LEVEL_ORDER.map((level) => (
          <li key={level}>
            <LevelBadge level={level} />
            <span className="legend-name">{LEVELS[level].name}</span>
            {starts && level !== 'low' && level !== 'unknown' && (
              <span className="legend-limit">
                {level === 'no_travel' && !starts.no_travel_at_limit ? 'over ' : 'from '}
                {starts[level]} {starts.unit}
              </span>
            )}
          </li>
        ))}
      </ul>
    </>
  )
}
