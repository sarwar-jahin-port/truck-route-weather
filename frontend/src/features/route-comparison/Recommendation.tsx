import type { Plan } from '../../api/types'
import { formatDuration, formatMiles, formatTime } from '../../lib/format'
import { LevelBadge } from '../../lib/LevelBadge'
import { LEVELS, worstCheckpoint } from '../../lib/risk'

interface Props {
  plan: Plan
  /** Called with the checkpoint that has the worst weather. */
  onShowWorst: (checkpoint: number) => void
}

/** Looks like a highway guide sign, or a warning sign when no route can be recommended. */
export function Recommendation({ plan, onShowWorst }: Props) {
  const { route_id: id, reasons } = plan.recommendation
  const route = plan.routes.find((option) => option.id === id)
  const worst = route ? worstCheckpoint(route) : null
  const isUnsafe = plan.routes.every(({ miles_by_level: miles }) => miles.no_travel > 0)

  return (
    <section className={`sign ${route ? '' : 'sign-warning'}`} aria-labelledby="recommendation">
      {route ? (
        <>
          <div className="sign-top">
            <span className="shield" aria-hidden="true">
              {route.rank}
            </span>
            <div>
              <p>Recommended</p>
              <h2 id="recommendation" tabIndex={-1}>
                {route.name}
              </h2>
            </div>
          </div>
          <p className="sign-facts">
            <span>{formatDuration(route.duration_seconds)}</span>
            <span>{formatMiles(route.distance_miles)}</span>
            <span>Arrive {formatTime(route.arrival, plan.destination.time_zone)}</span>
          </p>
          {worst && (
            <button
              type="button"
              className="sign-worst"
              onClick={() => {
                onShowWorst(worst.index)
              }}
            >
              <LevelBadge level={worst.checkpoint.level} />
              <span>
                Worst weather: {LEVELS[worst.checkpoint.level].name.toLowerCase()} risk
                {worst.cause && ` from ${worst.cause}`},{' '}
                {formatTime(worst.checkpoint.eta, worst.checkpoint.time_zone)}, mile{' '}
                {Math.round(worst.checkpoint.mile)}
              </span>
            </button>
          )}
        </>
      ) : (
        <h2 id="recommendation" tabIndex={-1}>
          {isUnsafe ? 'Do not travel: no safe route' : 'No route can be recommended'}
        </h2>
      )}
      <ul>
        {reasons.map((reason) => (
          <li key={reason}>{reason}</li>
        ))}
      </ul>
    </section>
  )
}
