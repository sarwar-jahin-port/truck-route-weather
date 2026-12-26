import type { Map as MapLibreMap } from 'maplibre-gl'
import { useEffect, useEffectEvent, useRef, useState } from 'react'

import type { Plan } from '../../api/types'
import type { Heatmap } from '../forecast-slider/heatmap'
import { truckAt } from '../trip-map/geometry'
import type { Shown, TripScene } from './scene'
import { addTerrain, keepInView, lookAt } from './terrain'

export type Problem = 'slow' | 'failed'

interface Props extends Shown {
  map: MapLibreMap
  plan: Plan
  /** The shading of the same plan. */
  heatmap: Heatmap
  /** Called when only the 2D map can go on. */
  onProblem: (problem: Problem) => void
}

/** False once the map is removed, or has lost the graphics card. Then there is nothing to undo. */
function isAlive({ style }: { style: unknown }): boolean {
  return Boolean(style)
}

/** Turns the map into the 3D view for as long as it is on the page. */
export function View3D({ map, plan, heatmap, route, hour, layer, onProblem }: Props) {
  const [scene, setScene] = useState<TripScene | null>(null)
  const report = useEffectEvent(onProblem)
  const visited = useRef<Plan>(null)
  const moment = Date.parse(plan.heatmap.hours[hour] ?? '')
  const [lon, lat] = truckAt(route, moment).position

  useEffect(() => {
    const removeTerrain = addTerrain(map)
    return () => {
      if (isAlive(map)) removeTerrain()
      visited.current = null
    }
  }, [map])

  // Go to the truck for each new plan. After that, leave the camera to the user when possible.
  useEffect(() => {
    if (visited.current === plan) keepInView(map, [lon, lat])
    else lookAt(map, [lon, lat])
    visited.current = plan
  }, [map, plan, lon, lat])

  // The 3D library is only downloaded here, so the 2D map never waits for it.
  useEffect(() => {
    let created: TripScene | null = null
    let isGone = false
    import('./scene')
      .then(({ TripScene }) => {
        if (isGone) return
        created = new TripScene(map, plan, heatmap, {
          hasMotion: !matchMedia('(prefers-reduced-motion: reduce)').matches,
          onTooSlow: () => {
            // The map is in the middle of drawing.
            setTimeout(() => {
              if (!isGone) report('slow')
            })
          },
        })
        map.addLayer(created)
        setScene(created)
      })
      .catch(() => {
        if (!isGone) report('failed')
      })
    return () => {
      isGone = true
      if (created && isAlive(map) && map.getLayer(created.id)) map.removeLayer(created.id)
      setScene(null)
    }
  }, [map, plan, heatmap])

  useEffect(() => {
    scene?.show({ route, hour, layer })
  }, [scene, route, hour, layer])

  return null
}
