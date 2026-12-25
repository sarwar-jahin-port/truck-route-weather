import { describe, expect, test } from 'vitest'

import { LEVELS } from '../../lib/risk'
import { recordedPlan } from '../../test/plan'
import { createHeatmap, paint, scaleOf, valuesOf, type Heatmap, type Layer } from './heatmap'

const heatmap = createHeatmap(recordedPlan)
const FULL = 165

/** The colour and strength of the pixel at a place, as painted for one hour. */
function pixelAt(
  { width, height, corners }: Heatmap,
  pixels: Uint8ClampedArray,
  [lon, lat]: number[],
): { color: string; alpha: number } {
  const mercator = (degrees: number) => Math.atanh(Math.sin((degrees * Math.PI) / 180))
  const [[west, north], , [east, south]] = corners
  const x = Math.floor((((lon ?? 0) - west) / (east - west)) * width)
  const y = Math.floor(
    ((mercator(north) - mercator(lat ?? 0)) / (mercator(north) - mercator(south))) * height,
  )
  const [r = 0, g = 0, b = 0, alpha = 0] = pixels.slice((y * width + x) * 4)
  const color = '#' + [r, g, b].map((part) => part.toString(16).padStart(2, '0')).join('')
  return { color, alpha }
}

function painted(layer: Layer, values: readonly (number | null)[]): Uint8ClampedArray {
  const pixels = new Uint8ClampedArray(heatmap.width * heatmap.height * 4)
  paint(heatmap, values, scaleOf(layer, recordedPlan.legend), pixels)
  return pixels
}

const everywhere = (value: number | null) => recordedPlan.heatmap.cells.map(() => value)

describe('blending', () => {
  test('the shares of the cells around each pixel add up to one', () => {
    for (let p = 0; p < heatmap.pixels.length; p += 97) {
      const shares = heatmap.weights.slice(p * 4, p * 4 + 4)
      expect(shares.reduce((sum, share) => sum + share, 0)).toBeCloseTo(1, 5)
    }
  })

  test('the middle of a cell has the level that the API gave it', () => {
    const levels = ['low', 'moderate', 'high', 'severe', 'no_travel'] as const
    const { cells, hours } = recordedPlan.heatmap
    const seen = new Set<string>()
    for (const hour of hours.keys()) {
      const values = valuesOf('risk', recordedPlan, hour)
      const pixels = painted('risk', values)
      cells.forEach((cell, i) => {
        const pixel = pixelAt(heatmap, pixels, cell)
        if (!pixel.alpha) return // Too far from a route.
        const level = levels[values[i] ?? 0] ?? 'low'
        expect(pixel.color).toBe(LEVELS[level].color)
        seen.add(level)
      })
    }
    expect(seen.size).toBe(levels.length)
  })
})

describe('the corridor', () => {
  test.each(recordedPlan.routes)('$name has full colour along its whole line', ({ line }) => {
    const pixels = painted('risk', everywhere(4))
    for (const point of line) expect(pixelAt(heatmap, pixels, point).alpha).toBe(FULL)
  })

  test('the picture is clear away from the routes', () => {
    const pixels = painted('risk', everywhere(4))
    expect(pixelAt(heatmap, pixels, [-121.95, 40.1]).alpha).toBe(0)
  })
})

describe('values', () => {
  const start = recordedPlan.routes[0]?.line[0] ?? []
  const at = (layer: Layer, value: number | null) =>
    pixelAt(heatmap, painted(layer, everywhere(value)), start)

  test('each limit from the API starts its own level', () => {
    const { moderate, high, severe, no_travel: noTravel } = recordedPlan.legend.snow_inches_per_hour
    expect(at('snow', moderate - 0.01).color).toBe(LEVELS.low.color)
    expect(at('snow', moderate).color).toBe(LEVELS.moderate.color)
    expect(at('snow', high).color).toBe(LEVELS.high.color)
    expect(at('snow', severe).color).toBe(LEVELS.severe.color)
    expect(at('snow', noTravel + 0.01).color).toBe(LEVELS.no_travel.color)
  })

  test.each(['wind_mph', 'rain_inches_per_hour', 'snow_inches_per_hour'] as const)(
    'No Travel for %s starts where the API says, at its limit or above it',
    (name) => {
      const limits = recordedPlan.legend[name]
      const layer = name.split('_')[0] as Layer
      expect(at(layer, limits.no_travel).color).toBe(
        LEVELS[limits.no_travel_at_limit ? 'no_travel' : 'severe'].color,
      )
    },
  )

  test('no snow leaves the map clear, and a little snow is faint', () => {
    expect(at('snow', 0).alpha).toBe(0)
    expect(at('snow', 0.1).alpha).toBeGreaterThan(0)
    expect(at('snow', 0.1).alpha).toBeLessThan(at('snow', 0.4).alpha)
  })

  test('weather that is not known is shown as Unknown, never as Low', () => {
    expect(at('risk', null).color).toBe(LEVELS.unknown.color)
    expect(at('snow', null).color).toBe(LEVELS.unknown.color)
    expect(at('snow', null).alpha).toBeGreaterThan(0)
  })

  test('one unknown cell does not hide or change the cells around it', () => {
    const cells = recordedPlan.heatmap.cells
    const gap = cells.findIndex(([lon, lat]) => lon === -121 && lat === 39)
    const values = everywhere(3)
    values[gap] = null
    const pixels = painted('risk', values)
    expect(pixelAt(heatmap, pixels, [-121, 39]).color).toBe(LEVELS.unknown.color)
    expect(pixelAt(heatmap, pixels, [-120.72, 39]).color).toBe(LEVELS.severe.color)
  })
})

test('a trip along one row of cells still has a picture', () => {
  const line = [
    [-100, 40],
    [-99, 40],
  ]
  const plan = {
    ...recordedPlan,
    routes: recordedPlan.routes.map((route) => ({ ...route, line })),
    heatmap: { ...recordedPlan.heatmap, cells: line },
  }
  const { width, height, pixels } = createHeatmap(plan)
  expect(width).toBeGreaterThan(height)
  expect(pixels.length).toBeGreaterThan(0)
})
