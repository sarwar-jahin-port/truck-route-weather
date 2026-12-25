import type { Legend } from '../../api/types'
import { LevelBadge } from '../../lib/LevelBadge'
import { LEVELS } from '../../lib/risk'

const RAISED = ['moderate', 'high', 'severe', 'no_travel'] as const

/** The limits come from the API, which is the only place that decides the risk. */
export function RiskRules({ legend }: { legend: Legend }) {
  const rows = [
    ['Wind (mph)', legend.wind_mph],
    ['Rain (in/h)', legend.rain_inches_per_hour],
    ['Snow (in/h)', legend.snow_inches_per_hour],
  ] as const
  return (
    <details className="risk-rules">
      <summary>How risk is decided</summary>
      <p>
        The worst of wind, rain and snow sets the level. Average risk runs from 0, all Low, to 4,
        all No Travel.
      </p>
      <p>
        The route line shows the risk when the truck gets there. The shading around it shows the
        weather at the time on the slider. It covers wide areas, so trust the checkpoint where the
        two differ.
      </p>
      <table>
        <thead>
          <tr>
            <th scope="col">From</th>
            {RAISED.map((level) => (
              <th key={level} scope="col">
                <LevelBadge level={level} /> {LEVELS[level].name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, limits]) => (
            <tr key={name}>
              <th scope="row">{name}</th>
              {RAISED.map((level) => (
                <td key={level}>
                  {level === 'no_travel' && !limits.no_travel_at_limit && 'over '}
                  {limits[level]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <ul>
        {legend.load_rules.map((rule) => (
          <li key={rule.min_wind_mph}>
            Load over {rule.over_lb.toLocaleString('en-US')} lb in wind of {rule.min_wind_mph} mph
            or more: {LEVELS[rule.level].name}
          </li>
        ))}
      </ul>
    </details>
  )
}
