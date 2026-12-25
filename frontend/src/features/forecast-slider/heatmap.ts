import type { Legend, Plan } from '../../api/types'
import { LEVELS } from '../../lib/risk'

export type Layer = 'risk' | 'wind' | 'rain' | 'snow'

/** The longest side of the picture. Fine enough for sharp edges, and quick to repaint. */
const MAX_PIXELS = 512
const NEIGHBOURS = 4
// Full colour near a route, and nothing about one cell away, where the forecast ends.
const FADE_FROM_CELLS = 0.8
const FADE_TO_CELLS = 1.15

/** What each pixel needs, worked out once for each plan so that a new hour is quick to paint. */
export interface Heatmap {
  width: number
  height: number
  /** Corners of the picture as longitude and latitude, clockwise from the top left. */
  corners: [Corner, Corner, Corner, Corner]
  /** Positions of the pixels that are near a route. The rest stay clear. */
  pixels: Uint32Array
  /** For each of those pixels, its strength from 0 to 1. */
  strength: Float32Array
  /** For each of those pixels, the cells around it, and how much each one counts. */
  cells: Uint16Array
  weights: Float32Array
}

type Corner = [longitude: number, latitude: number]

export function createHeatmap(plan: Plan): Heatmap {
  const { cells, cell_degrees: size } = plan.heatmap
  const lons = cells.map(([lon]) => lon ?? 0)
  const lats = cells.map(([, lat]) => lat ?? 0)
  const west = Math.min(...lons)
  const south = Math.min(...lats)
  const columns = Math.round((Math.max(...lons) - west) / size) + 1
  const rows = Math.round((Math.max(...lats) - south) / size) + 1
  const cellAt = new Map(
    lons.map((lon, i) => [
      Math.round(((lats[i] ?? 0) - south) / size) * columns + Math.round((lon - west) / size),
      i,
    ]),
  )

  // The map uses the Mercator projection, so the picture has to be even in it too.
  const left = west - size / 2
  const right = west + (columns - 0.5) * size
  const top = mercator(south + (rows - 0.5) * size)
  const bottom = mercator(south - size / 2)
  const scale = MAX_PIXELS / Math.max(right - left, top - bottom)
  const width = Math.ceil((right - left) * scale)
  const height = Math.ceil((top - bottom) * scale)

  const cellPixels = size * scale
  const distance = distanceToLines(
    plan.routes.map(({ line }) =>
      line.map(([lon = 0, lat = 0]) => [(lon - left) * scale, (top - mercator(lat)) * scale]),
    ),
    width,
    height,
  )

  const pixels: number[] = []
  const strength: number[] = []
  const nearby: number[] = []
  const weights: number[] = []
  for (let y = 0; y < height; y++) {
    const row = (latitude(top - (y + 0.5) / scale) - south) / size
    const rowBelow = Math.floor(row)
    for (let x = 0; x < width; x++) {
      const away = (distance[y * width + x] ?? Infinity) / cellPixels
      if (away >= FADE_TO_CELLS) continue
      const column = (left + (x + 0.5) / scale - west) / size
      const columnLeft = Math.floor(column)

      const found: [cell: number, weight: number][] = []
      for (const r of [rowBelow, rowBelow + 1]) {
        for (const c of [columnLeft, columnLeft + 1]) {
          const cell = c >= 0 && c < columns ? cellAt.get(r * columns + c) : undefined
          if (cell !== undefined)
            found.push([cell, share(Math.abs(row - r)) * share(Math.abs(column - c))])
        }
      }
      const total = found.reduce((sum, [, weight]) => sum + weight, 0)
      if (!total) continue

      pixels.push(y * width + x)
      strength.push(Math.min(1, (FADE_TO_CELLS - away) / (FADE_TO_CELLS - FADE_FROM_CELLS)))
      for (let i = 0; i < NEIGHBOURS; i++) {
        const [cell, weight] = found[i] ?? [0, 0]
        nearby.push(cell)
        weights.push(weight / total)
      }
    }
  }

  const north = latitude(top)
  const low = latitude(top - height / scale)
  const east = left + width / scale
  return {
    width,
    height,
    corners: [
      [left, north],
      [east, north],
      [east, low],
      [left, low],
    ],
    pixels: Uint32Array.from(pixels),
    strength: Float32Array.from(strength),
    cells: Uint16Array.from(nearby),
    weights: Float32Array.from(weights),
  }
}

// Blending can lose a trace of a value that is exactly on a limit.
const ROUNDING = 1e-6

export interface Scale {
  /** Where Moderate, High, Severe and No Travel start. */
  limits: [number, number, number, number]
  /** Whether small values are fainter. A risk level has no smaller values than Low. */
  isGradual: boolean
}

/** The limits come from the API, so a colour means the same here as on the cards. */
export function scaleOf(layer: Layer, legend: Legend): Scale {
  // Halfway between two levels, the picture changes from one to the other.
  if (layer === 'risk') return { limits: [0.5, 1.5, 2.5, 3.5], isGradual: false }
  const limits = {
    wind: legend.wind_mph,
    rain: legend.rain_inches_per_hour,
    snow: legend.snow_inches_per_hour,
  }[layer]
  const { moderate, high, severe, no_travel: noTravel, no_travel_at_limit: atLimit } = limits
  return {
    limits: [
      moderate * (1 - ROUNDING),
      high * (1 - ROUNDING),
      severe * (1 - ROUNDING),
      noTravel * (atLimit ? 1 - ROUNDING : 1 + ROUNDING),
    ],
    isGradual: true,
  }
}

export function valuesOf(layer: Layer, plan: Plan, hour: number): readonly (number | null)[] {
  const { heatmap } = plan
  const hours = {
    risk: heatmap.level,
    wind: heatmap.wind_mph,
    rain: heatmap.rain_inches_per_hour,
    snow: heatmap.snow_inches_per_hour,
  }[layer]
  return hours[hour] ?? []
}

/** Red, green and blue of each level, one after another. */
const COLORS = Uint8Array.from(
  (['low', 'moderate', 'high', 'severe', 'no_travel', 'unknown'] as const).flatMap((level) =>
    [1, 3, 5].map((at) => parseInt(LEVELS[level].color.slice(at, at + 2), 16)),
  ),
)
const UNKNOWN = 5
const ALPHA = 165
const LOW_ALPHA = 60

/** Paints one hour into the pixels of a canvas. */
export function paint(
  { pixels, strength, cells, weights }: Heatmap,
  values: readonly (number | null)[],
  { limits, isGradual }: Scale,
  target: Uint8ClampedArray,
): void {
  // Typed numbers are much quicker to read than an array that can hold null.
  const known = Float64Array.from(values, (value) => value ?? 0)
  const isKnown = Float64Array.from(values, (value) => (value === null ? 0 : 1))
  const hasGaps = isKnown.includes(0)
  const [moderate, high, severe, noTravel] = limits

  const blend = (from: Float64Array, first: number) =>
    (from[cells[first] as number] as number) * (weights[first] as number) +
    (from[cells[first + 1] as number] as number) * (weights[first + 1] as number) +
    (from[cells[first + 2] as number] as number) * (weights[first + 2] as number) +
    (from[cells[first + 3] as number] as number) * (weights[first + 3] as number)

  for (let p = 0; p < pixels.length; p++) {
    let value = blend(known, p * NEIGHBOURS)
    const weight = hasGaps ? blend(isKnown, p * NEIGHBOURS) : 1

    let color = UNKNOWN
    let alpha = ALPHA
    // When most of the surroundings are unknown, so is this pixel.
    if (weight >= 0.5) {
      value /= weight
      color =
        value < moderate ? 0 : value < high ? 1 : value < severe ? 2 : value < noTravel ? 3 : 4
      if (color === 0) alpha = isGradual ? (ALPHA * 0.75 * value) / moderate : LOW_ALPHA
    }

    const at = (pixels[p] as number) * 4
    target[at] = COLORS[color * 3] as number
    target[at + 1] = COLORS[color * 3 + 1] as number
    target[at + 2] = COLORS[color * 3 + 2] as number
    target[at + 3] = alpha * (strength[p] as number)
  }
}

/**
 * How much a cell counts at this distance, from 1 at its centre to 0 one cell away. The curve gives
 * rounder areas than a straight line, and keeps the exact value at the centre.
 */
function share(distance: number): number {
  return 1 - distance * distance * (3 - 2 * distance)
}

/** Mercator height, in degrees, so that it has the same unit as longitude. */
function mercator(lat: number): number {
  return (Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) * 180) / Math.PI
}

function latitude(y: number): number {
  return (Math.atan(Math.exp((y * Math.PI) / 180)) * 360) / Math.PI - 90
}

/**
 * For each pixel, roughly how far it is from the nearest line. Two passes over the picture hand
 * distances from pixel to pixel, which takes the same time however long the lines are.
 */
function distanceToLines(lines: number[][][], width: number, height: number): Float32Array {
  const distance = new Float32Array(width * height).fill(Infinity)
  for (const line of lines) {
    for (let i = 1; i < line.length; i++) {
      const [x0 = 0, y0 = 0] = line[i - 1] ?? []
      const [x1 = 0, y1 = 0] = line[i] ?? []
      const steps = Math.ceil(Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0))) || 1
      for (let s = 0; s <= steps; s++) {
        const x = Math.floor(x0 + ((x1 - x0) * s) / steps)
        const y = Math.floor(y0 + ((y1 - y0) * s) / steps)
        if (x >= 0 && x < width && y >= 0 && y < height) distance[y * width + x] = 0
      }
    }
  }

  const relax = (x: number, y: number, side: 1 | -1) => {
    const at = y * width + x
    let best = distance[at] as number
    const look = (dx: number, dy: number, cost: number) => {
      const nx = x + dx
      const ny = y + dy
      if (nx < 0 || nx >= width || ny < 0 || ny >= height) return
      best = Math.min(best, (distance[ny * width + nx] as number) + cost)
    }
    look(-side, 0, 1)
    look(0, -side, 1)
    look(-1, -side, Math.SQRT2)
    look(1, -side, Math.SQRT2)
    distance[at] = best
  }
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) relax(x, y, 1)
  for (let y = height - 1; y >= 0; y--) for (let x = width - 1; x >= 0; x--) relax(x, y, -1)
  return distance
}
