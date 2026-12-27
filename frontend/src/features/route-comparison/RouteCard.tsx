import type { Plan, Route } from '../../api/types'
import { formatDuration, formatMiles, formatTime } from '../../lib/format'
import { LevelBadge } from '../../lib/LevelBadge'
import { LEVEL_ORDER, LEVELS, stretchesOf } from '../../lib/risk'

const LONG_DRIVE_SECONDS = 11 * 3600

interface Props {
  route: Route
  plan: Plan
  isSelected: boolean
  onSelect: () => void
  /** Given where the map is behind this card. */
  onShowMap: (() => void) | undefined
}

export function RouteCard({ route, plan, isSelected, onSelect, onShowMap }: Props) {
  const isRecommended = route.id === plan.recommendation.route_id
  return (
    <li className="route-card" data-selected={isSelected}>
      <h3>
        <button type="button" aria-pressed={isSelected} onClick={onSelect}>
          <span className="shield" aria-hidden="true">
            {route.rank}
          </span>
          <span>{route.name}</span>
          {isRecommended && <span className="tag">Recommended</span>}
        </button>
      </h3>
      <RiskStrip route={route} />
      <ul className="level-miles" aria-label="Miles at each risk level">
        {LEVEL_ORDER.filter((level) => route.miles_by_level[level] > 0).map((level) => (
          <li key={level}>
            <LevelBadge level={level} />
            {LEVELS[level].name} <b>{formatMiles(route.miles_by_level[level])}</b>
          </li>
        ))}
      </ul>
      <dl>
        <div>
          <dt>Time</dt>
          <dd>{formatDuration(route.duration_seconds)}</dd>
        </div>
        <div>
          <dt>Distance</dt>
          <dd>{formatMiles(route.distance_miles)}</dd>
        </div>
        <div>
          <dt>Arrival</dt>
          <dd>{formatTime(route.arrival, plan.destination.time_zone)}</dd>
        </div>
        <div>
          <dt>Avg. risk</dt>
          <dd>
            {route.average_risk === null ? 'Unknown' : `${route.average_risk.toFixed(2)} of 4`}
          </dd>
        </div>
      </dl>
      {route.is_long_detour && <p className="note">Much longer than the fastest route.</p>}
      {route.duration_seconds > LONG_DRIVE_SECONDS && (
        <p className="note">Over 11 hours of driving. Arrival times leave out rest stops.</p>
      )}
      {isSelected && onShowMap && (
        <button type="button" className="show-map" onClick={onShowMap}>
          See on map
        </button>
      )}
    </li>
  )
}

/** The road from start to finish, coloured by risk. The miles below it say the same in words. */
function RiskStrip({ route }: { route: Route }) {
  return (
    <div className="risk-strip" aria-hidden="true">
      {stretchesOf(route).map(({ level, fromMile, toMile }) => (
        <span
          key={fromMile}
          style={{ flexGrow: toMile - fromMile, background: LEVELS[level].color }}
        />
      ))}
    </div>
  )
}
