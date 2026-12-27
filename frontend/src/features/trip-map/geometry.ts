import type { Feature, FeatureCollection, LineString } from 'geojson'

import type { Level, Route } from '../../api/types'
import { stretchesOf } from '../../lib/risk'

type Pair = [longitude: number, latitude: number]

const RADIANS = Math.PI / 180

/** Distance on a sphere, as a fraction of its radius. Only used to compare lengths. */
function arc([lonA, latA]: Pair, [lonB, latB]: Pair): number {
  const a =
    Math.sin(((latB - latA) * RADIANS) / 2) ** 2 +
    Math.cos(latA * RADIANS) *
      Math.cos(latB * RADIANS) *
      Math.sin(((lonB - lonA) * RADIANS) / 2) ** 2
  return 2 * Math.asin(Math.sqrt(a))
}

/** How far along the line each of its points is, and how much of that is one mile of road. */
function measure(route: Route): { at: number[]; perMile: number } {
  const line = route.line as Pair[]
  const at = [0]
  for (let i = 1; i < line.length; i++) {
    at.push((at[i - 1] ?? 0) + arc(line[i - 1] as Pair, line[i] as Pair))
  }
  // The line is simplified, so it is slightly shorter than the road.
  return { at, perMile: (at.at(-1) ?? 0) / route.distance_miles }
}

function between(from: Pair, to: Pair, part: number): Pair {
  return [from[0] + (to[0] - from[0]) * part, from[1] + (to[1] - from[1]) * part]
}

/** The route's line, cut where the risk level changes. */
export function linesByLevel(route: Route): FeatureCollection<LineString, { level: Level }> {
  const line = route.line as Pair[]
  const { at, perMile } = measure(route)

  let next = 1
  let start = line[0] as Pair
  const features = stretchesOf(route).map(
    ({ level, toMile }): Feature<LineString, { level: Level }> => {
      const end = toMile * perMile
      const coordinates = [start]
      while (next < line.length - 1 && (at[next] ?? 0) < end) coordinates.push(line[next++] as Pair)
      const from = line[next - 1] as Pair
      const to = line[next] as Pair
      const length = (at[next] ?? 0) - (at[next - 1] ?? 0)
      const part = length ? Math.min(1, (end - (at[next - 1] ?? 0)) / length) : 1
      start = between(from, to, part)
      coordinates.push(start)
      return {
        type: 'Feature',
        properties: { level },
        geometry: { type: 'LineString', coordinates },
      }
    },
  )
  return { type: 'FeatureCollection', features }
}

// The truck is drawn larger than life, so small bends in the road should not turn it.
const HEADING_MILES = 4

export interface Truck {
  mile: number
  position: Pair
  /** Which way the road goes around there, in degrees clockwise from north. */
  heading: number
  hasArrived: boolean
}

/** Where the truck is at a time in milliseconds, from the arrivals at the checkpoints around it. */
export function truckAt(route: Route, time: number): Truck {
  const mile = mileAt(route, time)
  const { at, perMile } = measure(route)
  const place = (atMile: number): Pair => {
    const line = route.line as Pair[]
    if (atMile <= 0) return line[0] as Pair
    if (atMile >= route.distance_miles) return line.at(-1) as Pair
    const target = atMile * perMile
    const end = Math.max(
      1,
      at.findIndex((distance) => distance >= target),
    )
    const length = (at[end] ?? 0) - (at[end - 1] ?? 0)
    const part = length ? (target - (at[end - 1] ?? 0)) / length : 0
    return between(line[end - 1] as Pair, line[end] as Pair, part)
  }
  return {
    mile,
    position: place(mile),
    heading: headingOf(place(mile - HEADING_MILES), place(mile + HEADING_MILES)),
    hasArrived: mile >= route.distance_miles,
  }
}

function mileAt({ checkpoints, distance_miles: distance }: Route, time: number): number {
  const after = checkpoints.findIndex(({ eta }) => Date.parse(eta) > time)
  if (after === -1) return distance
  const next = checkpoints[after]
  const last = checkpoints[after - 1]
  if (!last || !next) return 0
  const left = Date.parse(last.eta)
  const part = (time - left) / (Date.parse(next.eta) - left)
  return last.mile + (next.mile - last.mile) * part
}

function headingOf([lonA, latA]: Pair, [lonB, latB]: Pair): number {
  const east = (lonB - lonA) * Math.cos(latA * RADIANS)
  return (Math.atan2(east, latB - latA) / RADIANS + 360) % 360
}

const SAMPLES = 80

/** For each route, the place where it is furthest from the others, to put its number there. */
export function labelPositions(routes: Route[]): Pair[] {
  const samples = routes.map(({ line }) =>
    Array.from(
      { length: SAMPLES + 1 },
      (_, i) => line[Math.round((i / SAMPLES) * (line.length - 1))] as Pair,
    ),
  )
  return samples.map((own, index) => {
    const others = samples.filter((_, i) => i !== index).flat()
    let best = own[SAMPLES / 2] as Pair
    let furthest = 0
    for (const point of own) {
      const nearest = Math.min(...others.map((other) => arc(point, other)))
      if (nearest > furthest) [best, furthest] = [point, nearest]
    }
    return best
  })
}
