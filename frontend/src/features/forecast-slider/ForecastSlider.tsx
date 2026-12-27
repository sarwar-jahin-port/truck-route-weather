import { Marker, type CanvasSource, type Map as MapLibreMap } from 'maplibre-gl'
import { useEffect, useMemo, useState } from 'react'

import type { Plan } from '../../api/types'
import { formatTime, zoneName } from '../../lib/format'
import { truckAt } from '../trip-map/geometry'
import { View3D, type Problem } from '../view-3d/View3D'
import { createHeatmap, paint, scaleOf, valuesOf, type Layer } from './heatmap'
import { Legend } from './Legend'

const LAYERS: readonly { value: Layer | null; name: string }[] = [
  { value: 'risk', name: 'Risk' },
  { value: 'wind', name: 'Wind' },
  { value: 'rain', name: 'Rain' },
  { value: 'snow', name: 'Snow' },
  { value: null, name: 'Off' },
]
const HOUR_MS = 3_600_000
const PLAY_STEP_MS = 450
const HEATMAP = 'heatmap'

interface Props {
  map: MapLibreMap | null
  plan: Plan | null
  routeId: string | null
  checkpoint: number | null
  is3D: boolean
  onProblem3D: (problem: Problem) => void
}

/**
 * The weather around the routes at one hour, and where the truck is then. The hour lives here and
 * nowhere above, so moving the slider does not touch the cards. Every hour came with the plan, so
 * it does not call the API either.
 */
export function ForecastSlider({ map, plan, routeId, checkpoint, is3D, onProblem3D }: Props) {
  const [hour, setHour] = useState(0)
  const [layer, setLayer] = useState<Layer | null>('risk')
  const [isPlaying, setIsPlaying] = useState(false)

  const hours = plan?.heatmap.hours ?? []
  const lastHour = Math.max(0, hours.length - 1)
  const route = plan?.routes.find(({ id }) => id === routeId)

  // Go to departure for a new plan, and to the hour of arrival for a chosen checkpoint.
  const [seen, setSeen] = useState({ plan, checkpoint })
  if (seen.plan !== plan || seen.checkpoint !== checkpoint) {
    setSeen({ plan, checkpoint })
    const chosen = checkpoint === null ? undefined : route?.checkpoints[checkpoint]
    if (chosen) {
      const passed = Date.parse(chosen.eta) - Date.parse(hours[0] ?? chosen.eta)
      setHour(Math.min(lastHour, Math.round(passed / HOUR_MS)))
    } else if (seen.plan !== plan) setHour(0)
    setIsPlaying(false)
  }
  if (isPlaying && hour >= lastHour) setIsPlaying(false)

  useEffect(() => {
    if (!isPlaying) return
    const timer = setInterval(() => {
      setHour((current) => current + 1)
    }, PLAY_STEP_MS)
    return () => {
      clearInterval(timer)
    }
  }, [isPlaying])

  const picture = useMemo(() => {
    if (!map || !plan) return null
    const heatmap = createHeatmap(plan)
    const canvas = document.createElement('canvas')
    canvas.width = heatmap.width
    canvas.height = heatmap.height
    const context = canvas.getContext('2d')
    return (
      context && { heatmap, canvas, context, image: new ImageData(canvas.width, canvas.height) }
    )
  }, [map, plan])

  useEffect(() => {
    if (!map || !picture) return
    if (map.getLayer(HEATMAP)) map.removeLayer(HEATMAP).removeSource(HEATMAP)
    map.addSource(HEATMAP, {
      type: 'canvas',
      canvas: picture.canvas,
      coordinates: picture.heatmap.corners,
      animate: false,
    })
    // Under the routes and the names of places.
    map.addLayer(
      { id: HEATMAP, type: 'raster', source: HEATMAP, paint: { 'raster-fade-duration': 0 } },
      'other-routes-edge',
    )
  }, [map, picture])

  // Waiting for the next frame means that quick moves of the slider are painted once.
  useEffect(() => {
    if (!map || !plan || !picture) return
    const frame = requestAnimationFrame(() => {
      const { heatmap, context, image } = picture
      map.setLayoutProperty(HEATMAP, 'visibility', layer ? 'visible' : 'none')
      if (!layer) return
      paint(heatmap, valuesOf(layer, plan, hour), scaleOf(layer, plan.legend), image.data)
      context.putImageData(image, 0, 0)
      const source = map.getSource<CanvasSource>(HEATMAP)
      // Copies the picture to the map once, instead of on every frame.
      source?.play()
      source?.pause()
    })
    return () => {
      cancelAnimationFrame(frame)
    }
  }, [map, plan, picture, layer, hour])

  const moment = hours[hour]
  const truck = route && moment ? truckAt(route, Date.parse(moment)) : null
  const [lon, lat] = truck?.position ?? []
  const truckMarker = useMemo(() => new Marker({ element: truckElement() }), [])
  // The 3D view has a truck of its own.
  useEffect(() => {
    if (!map || is3D || lon === undefined || lat === undefined) truckMarker.remove()
    else truckMarker.setLngLat([lon, lat]).addTo(map)
  }, [truckMarker, map, is3D, lon, lat])

  const time =
    plan && moment
      ? `${formatTime(moment, plan.origin.time_zone)} ${zoneName(moment, plan.origin.time_zone)}`
      : 'Waiting for a trip'
  let place = ''
  if (truck)
    place = truck.hasArrived
      ? 'Truck has arrived'
      : `Truck at mile ${String(Math.round(truck.mile))}`

  return (
    <>
      <Legend layer={layer ?? 'risk'} limits={plan?.legend} />
      {is3D && map && plan && route && picture && (
        <View3D
          {...{ map, plan, route, hour, layer }}
          heatmap={picture.heatmap}
          onProblem={onProblem3D}
        />
      )}
      <section className="forecast" aria-label="Weather over the next 48 hours">
        <div className="time-bar">
          <button
            type="button"
            className="play"
            aria-label={isPlaying ? 'Pause' : 'Play'}
            disabled={!plan}
            onClick={() => {
              if (!isPlaying && hour >= lastHour) setHour(0)
              setIsPlaying(!isPlaying)
            }}
          >
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d={isPlaying ? 'M7 5h3.5v14H7zM13.5 5H17v14h-3.5z' : 'M8 5v14l11-7z'} />
            </svg>
          </button>
          <p>
            <b>{time}</b>
            {plan && (
              <>
                <span>{hour ? `${String(hour)} h after departure` : 'At departure'}</span>
                <span>{place}</span>
              </>
            )}
          </p>
          <input
            type="range"
            aria-label="Hours after departure"
            aria-valuetext={`${time}, ${place}`}
            min={0}
            max={lastHour || 48}
            value={hour}
            disabled={!plan}
            onChange={(event) => {
              setIsPlaying(false)
              setHour(event.target.valueAsNumber)
            }}
          />
        </div>
        <fieldset className="segments">
          <legend className="visually-hidden">Weather to show on the map</legend>
          {LAYERS.map(({ value, name }) => (
            <label key={name}>
              <input
                type="radio"
                name="layer"
                checked={value === layer}
                onChange={() => {
                  setLayer(value)
                }}
              />
              <span>{name}</span>
            </label>
          ))}
        </fieldset>
      </section>
    </>
  )
}

function truckElement(): HTMLDivElement {
  const element = document.createElement('div')
  element.className = 'truck'
  element.innerHTML =
    '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 6h12v10H2zM15.5 9H19l3 3.5V16h-6.5z"/><circle cx="6.5" cy="17" r="2.2"/><circle cx="17.5" cy="17" r="2.2"/></svg>'
  return element
}
