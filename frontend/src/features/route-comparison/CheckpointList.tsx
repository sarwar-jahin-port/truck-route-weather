import { useEffect, useEffectEvent, useRef } from 'react'

import type { Checkpoint, Route } from '../../api/types'
import { formatInches, formatTime, formatWind, zoneName } from '../../lib/format'
import { LevelBadge } from '../../lib/LevelBadge'
import { describeCauses, LEVELS } from '../../lib/risk'

interface Props {
  route: Route
  selected: number | null
  onSelect: (index: number | null) => void
  /** Given where the map is behind this list. */
  onShowMap: (() => void) | undefined
  /** Whether the list may scroll to a checkpoint chosen on the map. */
  canFollow: boolean
}

export function CheckpointList({ route, selected, onSelect, onShowMap, canFollow }: Props) {
  const list = useRef<HTMLOListElement>(null)
  const follow = useEffectEvent((index: number) => {
    if (canFollow)
      list.current?.children[index]?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  })

  useEffect(() => {
    // Brings a checkpoint chosen on the map into view.
    if (selected !== null) follow(selected)
  }, [selected])

  return (
    <section className="checkpoints" aria-labelledby="checkpoints">
      <h2 id="checkpoints">Weather along route {route.rank}</h2>
      <p>What to expect when the truck gets to each checkpoint.</p>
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
            {index === selected && <Details checkpoint={checkpoint} onShowMap={onShowMap} />}
          </li>
        ))}
      </ol>
    </section>
  )
}

function Details({ checkpoint, onShowMap }: { checkpoint: Checkpoint } & Pick<Props, 'onShowMap'>) {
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
      {onShowMap && (
        <button type="button" className="show-map" onClick={onShowMap}>
          See on map
        </button>
      )}
    </div>
  )
}
