import { useState } from 'react'

import type { Departure, Plan } from '../../api/types'
import { formatTime, zoneName } from '../../lib/format'
import { LevelBadge } from '../../lib/LevelBadge'
import { LEVEL_ORDER, LEVELS } from '../../lib/risk'
import { describeGain, describeWait, suggested } from './advice'

interface Props {
  plan: Plan
  isPlanning: boolean
  /** Called with the date and time at the origin, as the form writes it. */
  onChoose: (departureLocal: string) => void
}

/** Whether waiting helps, and the weather for leaving at any of the next 48 hours. */
export function DepartureAdvisor({ plan, isPlanning, onChoose }: Props) {
  const { options, first_without_severe: first, lowest_risk: lowest } = plan.departures
  const best = suggested(plan.departures)
  const [index, setIndex] = useState(best)

  const now = options[0]
  const chosen = options[index]
  const better = options[best]
  // Close to the last day that can be planned, there is nothing to compare.
  if (!now || !chosen || !better || options.length < 2) return null

  const zone = plan.origin.time_zone
  const clock = ({ departure }: Departure) => formatTime(departure, zone)
  const gain = describeGain(now, better)
  const route = plan.routes.find(({ id }) => id === chosen.route_id)
  const worst = LEVELS[chosen.worst_level].name

  return (
    <section className="departures" aria-labelledby="departures">
      <h2 id="departures">When to leave</h2>
      {best ? (
        <p>
          <b>
            Leave {describeWait(now, better)}, {clock(better)}.
          </b>{' '}
          {gain && `${gain}.`}
        </p>
      ) : (
        <p>
          {now.worst_level === 'low' || now.worst_level === 'moderate' ? (
            <>
              <b>Your time is fine.</b> It has no High or worse weather, so there is no need to
              wait.
            </>
          ) : (
            <>
              <b>Waiting does not help.</b> No departure until {clock(options.at(-1) ?? now)} has
              fewer dangerous miles.
            </>
          )}
        </p>
      )}

      {first !== null && first > 0 && lowest !== first && (
        <div className="departure-picks">
          {(
            [
              ['First without severe weather', first],
              ['Lowest risk', lowest],
            ] as const
          ).map(([name, position]) => (
            <button
              key={name}
              type="button"
              aria-pressed={index === position}
              onClick={() => {
                setIndex(position)
              }}
            >
              {name}
            </button>
          ))}
        </div>
      )}

      <div className="departure-chart">
        <div className="departure-bars" aria-hidden="true">
          {options.map((option) => (
            <i
              key={option.departure}
              data-level={option.worst_level}
              style={{
                height: `${String(height(option))}%`,
                background: LEVELS[option.worst_level].color,
              }}
            />
          ))}
        </div>
        <input
          type="range"
          aria-label="Departure to compare"
          aria-valuetext={`${clock(chosen)}, ${describeWait(now, chosen)}, worst weather ${worst}`}
          min={0}
          max={options.length - 1}
          value={index}
          onChange={(event) => {
            setIndex(event.target.valueAsNumber)
          }}
        />
        <p className="departure-ends" aria-hidden="true">
          <span>{clock(now)}</span>
          <span>{clock(options.at(-1) ?? now)}</span>
        </p>
      </div>

      <div className="departure-choice">
        <p>
          <b>
            {clock(chosen)} {zoneName(chosen.departure, zone)}
          </b>
          <span>{describeWait(now, chosen)}</span>
        </p>
        <p>
          <LevelBadge level={chosen.worst_level} />
          <span>Worst weather: {worst}</span>
        </p>
        <p className="note">
          {route?.name}. Arrive {formatTime(chosen.arrival, plan.destination.time_zone)}.
        </p>
        {index > 0 && (
          <button
            type="button"
            className="primary"
            disabled={isPlanning}
            onClick={() => {
              onChoose(chosen.departure_local)
            }}
          >
            Use this departure
          </button>
        )}
      </div>
    </section>
  )
}

/** Higher for more danger, so that the colour is not the only sign. */
function height({ worst_level: level }: Departure): number {
  return level === 'unknown' ? 100 : (LEVEL_ORDER.indexOf(level) + 1) * 20
}
