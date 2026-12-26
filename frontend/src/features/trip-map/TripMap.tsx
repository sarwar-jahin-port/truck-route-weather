import 'maplibre-gl/dist/maplibre-gl.css'

import type { FeatureCollection } from 'geojson'
import {
  AttributionControl,
  LngLatBounds,
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  Popup,
  setWorkerUrl,
  type ExpressionSpecification,
  type GeoJSONSource,
} from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useEffect, useEffectEvent, useRef, useState } from 'react'

import type { Plan } from '../../api/types'
import { formatTime } from '../../lib/format'
import { describeCauses, LEVEL_ORDER, LEVELS } from '../../lib/risk'
import { ForecastSlider } from '../forecast-slider/ForecastSlider'
import { allowTurning, HEIGHT_FACTOR, keepInView } from '../view-3d/terrain'
import type { Problem } from '../view-3d/View3D'
import { labelPositions, linesByLevel } from './geometry'

setWorkerUrl(workerUrl)

const STYLE_URL = 'https://tiles.openfreemap.org/styles/positron'
const CREDITS =
  'Routes <a href="https://project-osrm.org/">OSRM</a> | Weather <a href="https://open-meteo.com/">Open-Meteo</a> | Places <a href="https://photon.komoot.io/">Photon</a>, <a href="https://www.geonames.org/">GeoNames</a>'
const INK = '#14211c'
const TAP_REACH_PX = 10
const SMALL_MAP_PX = 640
const CREDITS_MS = 6000
const NO_PADDING = { top: 0, bottom: 0, left: 0, right: 0 }
// The bars above and below the map on a phone, as in styles.css.
const PHONE_PADDING = { top: 124, bottom: 252, left: 0, right: 0 }
const MAP_ONLY_PADDING = { top: 60, bottom: 96, left: 0, right: 0 }
const PROBLEMS: Record<Problem, string> = {
  slow: '3D was too slow on this device, so this is the 2D map.',
  failed: '3D could not be shown, so this is the 2D map.',
}
const EMPTY: FeatureCollection = { type: 'FeatureCollection', features: [] }

const LEVEL_COLOR = [
  'match',
  ['get', 'level'],
  ...LEVEL_ORDER.flatMap((level) => [level, LEVELS[level].color]),
  LEVELS.unknown.color,
] as unknown as ExpressionSpecification

interface Props {
  plan: Plan | null
  routeId: string | null
  checkpoint: number | null
  /** The map is under the other parts of the page, which leave less of it to see. */
  isPhone: boolean
  isMapOnly: boolean
  onMapOnly: (isMapOnly: boolean) => void
  onSelectRoute: (id: string) => void
  onSelectCheckpoint: (index: number | null) => void
}

export default function TripMap(props: Props) {
  const { plan, routeId, checkpoint, isPhone, isMapOnly } = props
  const container = useRef<HTMLDivElement>(null)
  const [map, setMap] = useState<MapLibreMap | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [hasFailed, setHasFailed] = useState(false)
  const [is3D, setIs3D] = useState(false)
  const [problem, setProblem] = useState<Problem | null>(null)

  const onTap = useEffectEvent((source: string, id: string | number | undefined) => {
    if (source === 'checkpoints') props.onSelectCheckpoint(Number(id))
    else if (id !== undefined) props.onSelectRoute(String(id))
  })

  const onLost = useEffectEvent(() => {
    if (is3D) {
      setIs3D(false)
      setProblem('failed')
    }
    setMap(null)
    setAttempt(attempt + 1)
  })

  useEffect(() => {
    if (!container.current) return
    let created: MapLibreMap
    try {
      created = new MapLibreMap({
        container: container.current,
        style: STYLE_URL,
        center: [-96, 39],
        zoom: 3,
        attributionControl: false,
      })
    } catch {
      // This browser cannot draw the map. The lists beside it hold the same facts.
      // eslint-disable-next-line react-hooks/set-state-in-effect -- known only after trying
      setHasFailed(true)
      return
    }
    allowTurning(created, false)
    created.addControl(new NavigationControl({ showCompass: false }), 'top-right')
    created.addControl(new AttributionControl({ compact: true, customAttribution: CREDITS }))
    created.on('load', () => {
      addLayers(created)
      setMap(created)
    })
    // The browser can take the graphics card away, mostly on phones. A new map gets it back.
    created.on('webglcontextlost', onLost)
    let hasStyle = false
    created.on('style.load', () => (hasStyle = true))
    created.on('error', () => {
      // A missing tile is not worth a message, but without its style there is no map at all.
      if (!hasStyle) setHasFailed(true)
    })
    created.on('click', ({ point }) => {
      const [hit] = created.queryRenderedFeatures(
        [
          [point.x - TAP_REACH_PX, point.y - TAP_REACH_PX],
          [point.x + TAP_REACH_PX, point.y + TAP_REACH_PX],
        ],
        { layers: ['checkpoints', 'other-routes'] },
      )
      if (hit) onTap(hit.source, hit.properties.id as string | number)
    })
    for (const layer of ['checkpoints', 'other-routes']) {
      created.on('mouseenter', layer, () => (created.getCanvas().style.cursor = 'pointer'))
      created.on('mouseleave', layer, () => (created.getCanvas().style.cursor = ''))
    }
    // On a small map the open credits would cover the routes. They stay one tap away.
    const hideCredits = setTimeout(() => {
      if (created.getContainer().clientWidth > SMALL_MAP_PX) return
      const credits = created.getContainer().querySelector('.maplibregl-ctrl-attrib')
      credits?.removeAttribute('open')
      credits?.classList.remove('maplibregl-compact-show')
    }, CREDITS_MS)
    return () => {
      clearTimeout(hideCredits)
      created.remove()
      setMap(null)
    }
  }, [attempt])

  // Keeps whatever the map shows out from under the bars and the sheet.
  useEffect(() => {
    map?.setPadding(!isPhone ? NO_PADDING : isMapOnly ? MAP_ONLY_PADDING : PHONE_PADDING)
  }, [map, isPhone, isMapOnly])

  // Show the whole trip when a new plan arrives, and after the 3D view, which stays near the truck.
  useEffect(() => {
    if (!map || !plan || is3D) return
    const bounds = new LngLatBounds()
    for (const route of plan.routes) {
      for (const [lon, lat] of route.line) bounds.extend([lon ?? 0, lat ?? 0])
    }
    // After a phone is turned, the map has not seen its new size yet.
    map.resize()
    map.fitBounds(bounds, {
      // The zoom buttons are on the right.
      padding:
        map.getContainer().clientWidth > SMALL_MAP_PX
          ? 56
          : { top: 52, bottom: 20, left: 28, right: 28 },
      maxZoom: 11,
      pitch: 0,
    })
  }, [map, plan, is3D, isPhone])

  useEffect(() => {
    if (!map || !plan) return
    const ends = [
      { place: plan.origin, name: 'A' },
      { place: plan.destination, name: 'B' },
    ].map(({ place, name }) =>
      // The 3D truck starts and ends here, so the letters go above it.
      new Marker({ element: marker('end-marker', name), offset: is3D ? [0, -44] : [0, 0] })
        .setLngLat([place.lon, place.lat])
        .addTo(map),
    )
    return () => {
      for (const end of ends) end.remove()
    }
  }, [map, plan, is3D])

  useEffect(() => {
    if (!map || !plan) return
    const selected = plan.routes.find(({ id }) => id === routeId)
    setData(map, 'other-routes', {
      type: 'FeatureCollection',
      features: plan.routes
        .filter((route) => route !== selected)
        .map(({ id, line }) => ({
          type: 'Feature',
          properties: { id },
          geometry: { type: 'LineString', coordinates: line },
        })),
    })
    setData(map, 'selected-route', selected ? linesByLevel(selected) : EMPTY)

    const places = labelPositions(plan.routes)
    const shields = plan.routes.map((route, index) => {
      const element = marker('shield', String(route.rank))
      element.dataset.selected = String(route === selected)
      element.addEventListener('click', (event) => {
        event.stopPropagation()
        onTap('other-routes', route.id)
      })
      // Beside the selected route, where it would otherwise hide a checkpoint.
      return new Marker({ element, offset: route === selected ? [0, -26] : [0, 0] })
        .setLngLat(places[index] ?? [0, 0])
        .addTo(map)
    })
    return () => {
      for (const shield of shields) shield.remove()
    }
  }, [map, plan, routeId])

  useEffect(() => {
    if (!map || !plan) return
    const checkpoints = plan.routes.find(({ id }) => id === routeId)?.checkpoints ?? []
    setData(map, 'checkpoints', {
      type: 'FeatureCollection',
      features: checkpoints.map(({ lat, lon, level }, id) => ({
        type: 'Feature',
        properties: {
          id,
          level,
          letter: LEVELS[level].letter,
          textColor: LEVELS[level].textColor,
          selected: id === checkpoint,
        },
        geometry: { type: 'Point', coordinates: [lon, lat] },
      })),
    })

    const chosen = checkpoint === null ? undefined : checkpoints[checkpoint]
    if (!chosen) return
    const text = document.createElement('p')
    const title = document.createElement('b')
    title.textContent = `Mile ${String(Math.round(chosen.mile))}: ${LEVELS[chosen.level].name}`
    const cause = describeCauses(chosen)
    text.append(
      title,
      formatTime(chosen.eta, chosen.time_zone),
      cause && `, ${cause.toLowerCase()}`,
    )
    const popup = new Popup({ closeButton: false, closeOnClick: false, offset: 14 })
      .setLngLat([chosen.lon, chosen.lat])
      .setDOMContent(text)
      .addTo(map)
    keepInView(map, [chosen.lon, chosen.lat])
    return () => {
      popup.remove()
    }
  }, [map, plan, routeId, checkpoint])

  return (
    <>
      <div ref={container} className="map" data-ready={map !== null} />
      {hasFailed && (
        <p className="map-failure" role="status">
          The map cannot be shown. The routes and checkpoints are listed beside it.
        </p>
      )}
      <ForecastSlider
        {...{ map, plan, routeId, checkpoint, is3D }}
        onProblem3D={(found) => {
          setIs3D(false)
          setProblem(found)
        }}
      />
      <button
        type="button"
        className="map-only"
        aria-pressed={isMapOnly}
        aria-label="Full-screen map"
        onClick={() => {
          props.onMapOnly(!isMapOnly)
        }}
      >
        <svg className="icon" viewBox="0 0 24 24" aria-hidden="true">
          <path
            d={
              isMapOnly
                ? 'M9 4v5H4m16 0h-5V4m0 16v-5h5M4 15h5v5'
                : 'M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5'
            }
          />
        </svg>
      </button>
      {map && plan && (
        <fieldset className="segments view-switch">
          <legend className="visually-hidden">Map view</legend>
          {['2D', '3D'].map((name) => (
            <label key={name}>
              <input
                type="radio"
                name="view"
                checked={is3D === (name === '3D')}
                onChange={() => {
                  setIs3D(name === '3D')
                  setProblem(null)
                }}
              />
              <span>{name}</span>
            </label>
          ))}
        </fieldset>
      )}
      <p className="view-note" role="status">
        {is3D && `Heights are drawn ${String(HEIGHT_FACTOR)} times taller`}
        {problem && PROBLEMS[problem]}
      </p>
    </>
  )
}

function marker(className: string, text: string): HTMLDivElement {
  const element = document.createElement('div')
  element.className = className
  element.textContent = text
  return element
}

function setData(map: MapLibreMap, source: string, data: FeatureCollection) {
  void map.getSource<GeoJSONSource>(source)?.setData(data)
}

function addLayers(map: MapLibreMap) {
  for (const id of ['other-routes', 'selected-route', 'checkpoints']) {
    map.addSource(id, { type: 'geojson', data: EMPTY })
  }
  const firstLabel = map.getStyle().layers.find(({ type }) => type === 'symbol')?.id
  const layout = { 'line-cap': 'round', 'line-join': 'round' } as const

  map.addLayer(
    {
      id: 'other-routes-edge',
      type: 'line',
      source: 'other-routes',
      layout,
      paint: { 'line-color': '#ffffff', 'line-width': 7 },
    },
    firstLabel,
  )
  map.addLayer(
    {
      id: 'other-routes',
      type: 'line',
      source: 'other-routes',
      layout,
      paint: { 'line-color': '#6f7f80', 'line-width': 4 },
    },
    firstLabel,
  )
  map.addLayer(
    {
      id: 'selected-route-edge',
      type: 'line',
      source: 'selected-route',
      layout,
      paint: { 'line-color': INK, 'line-width': 10 },
    },
    firstLabel,
  )
  map.addLayer(
    {
      id: 'selected-route',
      type: 'line',
      source: 'selected-route',
      layout: { 'line-join': 'round' },
      paint: { 'line-color': LEVEL_COLOR, 'line-width': 6 },
    },
    firstLabel,
  )
  const isSelected: ExpressionSpecification = ['boolean', ['get', 'selected'], false]
  map.addLayer({
    id: 'checkpoints',
    type: 'circle',
    source: 'checkpoints',
    paint: {
      'circle-color': LEVEL_COLOR,
      'circle-stroke-color': ['case', isSelected, INK, '#ffffff'],
      'circle-stroke-width': ['case', isSelected, 4, 2],
      'circle-radius': [
        'interpolate',
        ['linear'],
        ['zoom'],
        5,
        ['case', isSelected, 9, 4],
        8,
        ['case', isSelected, 11, 10],
      ],
    },
  })
  map.addLayer({
    id: 'checkpoint-letters',
    type: 'symbol',
    source: 'checkpoints',
    minzoom: 7,
    layout: {
      'text-field': ['get', 'letter'],
      'text-font': ['Noto Sans Bold'],
      'text-size': 12,
      'text-allow-overlap': true,
    },
    paint: { 'text-color': ['get', 'textColor'] },
  })
}
