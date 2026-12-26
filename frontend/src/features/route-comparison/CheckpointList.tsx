import { useEffect, useRef } from 'react'

import type { Checkpoint, Route } from '../../api/types'
import { formatInches, formatTime, formatWind, zoneName } from '../../lib/format'
import { LevelBadge } from '../../lib/LevelBadge'
import { describeCauses, LEVELS } from '../../lib/risk'

interface Props {
  route: Route
  selected: number | null
  onSelect: (index: number | null) => void
}

export function CheckpointList({ route, selected, onSelect }: Props) {
  const list = useRef<HTMLOListElement>(null)

  useEffect(() => {
    // Brings a checkpoint chosen on the map into view.
    if (selected !== null)
      list.current?.children[selected]?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [selected])

  return (
    <section className="checkpoints" aria-labelledby="checkpoints">
      <h2 id="checkpoints">Checkpoints on route {route.rank}</h2>
      <p>The weather expected when the truck gets there.</p>
      <ol ref={list}>
        {route.checkpoints.map((checkpoint, index) => (
          <li key={checkpoint.mile} data-selected={index === selected}>
            <button
              type="button"
              aria-expanded={index === selected}
              onClick={() => {
                onSelect(index === selected ? null : index)
              }}
            >
              <span className="mile">Mile {Math.round(checkpoint.mile)}</span>
              <span className="eta">{formatTime(checkpoint.eta, checkpoint.time_zone)}</span>
              <span className="level">
                <LevelBadge level={checkpoint.level} />
                {LEVELS[checkpoint.level].name}
              </span>
              <span className="cause">{describeCauses(checkpoint)}</span>
            </button>
            {index === selected && <Details checkpoint={checkpoint} />}
          </li>
        ))}
      </ol>
    </section>
  )
}

function Details({ checkpoint }: { checkpoint: Checkpoint }) {
  const { weather } = checkpoint
  return (
    <div className="checkpoint-details">
      <dl>
        <div>
          <dt>Wind</dt>
          <dd>{formatWind(weather.wind_mph, weather.wind_from_degrees)}</dd>
        </div>
        <div>
          <dt>Gusts</dt>
          <dd>{formatWind(weather.gust_mph, null)}</dd>
        </div>
        <div>
          <dt>Rain</dt>
          <dd>{formatInches(weather.rain_inches_per_hour)}</dd>
        </div>
        <div>
          <dt>Snow</dt>
          <dd>{formatInches(weather.snow_inches_per_hour)}</dd>
        </div>
      </dl>
      {checkpoint.load_raised_level && <p>The weight of the load raises the risk in this wind.</p>}
      {checkpoint.level === 'unknown' && <p>There is no complete forecast for this time.</p>}
      <p>
        Arrival is shown in {zoneName(checkpoint.eta, checkpoint.time_zone)}, the local time there.
      </p>
    </div>
  )
}
