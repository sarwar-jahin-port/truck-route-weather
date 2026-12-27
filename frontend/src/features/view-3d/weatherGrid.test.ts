import { expect, test } from 'vitest'

import type { Plan } from '../../api/types'
import { recordedPlan } from '../../test/plan'
import { createWeatherGrid, fillWeatherGrid, NO_FORECAST } from './weatherGrid'

const PARTS = 4

/** What the grid holds at the centre of a cell of the plan. */
function at(plan: Plan, hour: number, cell: number): number[] {
  const grid = createWeatherGrid(plan)
  fillWeatherGrid(grid, plan, hour)
  const [lon = 0, lat = 0] = plan.heatmap.cells[cell] ?? []
  const column = Math.round((lon - grid.west) / grid.cellDegrees)
  const row = Math.round((lat - grid.south) / grid.cellDegrees)
  const first = (row * grid.columns + column) * PARTS
  return [...grid.data.slice(first, first + PARTS)]
}

test('each cell has the rain, snow and wind speed of its hour', () => {
  const { heatmap } = recordedPlan
  for (const hour of [0, 3, heatmap.hours.length - 1]) {
    heatmap.cells.forEach((_, cell) => {
      const [rain = NaN, snow = NaN, east = NaN, north = NaN] = at(recordedPlan, hour, cell)
      expect(rain).toBeCloseTo(heatmap.rain_inches_per_hour[hour]?.[cell] ?? NaN, 5)
      expect(snow).toBeCloseTo(heatmap.snow_inches_per_hour[hour]?.[cell] ?? NaN, 5)
      expect(Math.hypot(east, north)).toBeCloseTo(heatmap.wind_mph[hour]?.[cell] ?? NaN, 4)
    })
  }
})

test.each([
  ['north', 0, [0, -20]],
  ['east', 90, [-20, 0]],
  ['south-west', 225, [14.142, 14.142]],
])('wind from the %s blows the opposite way', (_, from, [east, north]) => {
  const plan = {
    ...recordedPlan,
    heatmap: {
      ...recordedPlan.heatmap,
      wind_mph: [recordedPlan.heatmap.cells.map(() => 20)],
      wind_from_degrees: [recordedPlan.heatmap.cells.map(() => from)],
    },
  } as Plan
  const cell = at(plan, 0, 5)
  expect(cell[2]).toBeCloseTo(east ?? NaN, 2)
  expect(cell[3]).toBeCloseTo(north ?? NaN, 2)
})

test('a cell with a missing value, and a place with no cell, have no forecast', () => {
  const { heatmap } = recordedPlan
  const plan = {
    ...recordedPlan,
    heatmap: {
      ...heatmap,
      snow_inches_per_hour: [heatmap.cells.map((_, i) => (i === 5 ? null : 0))],
    },
  } as Plan
  expect(at(plan, 0, 5)).toEqual([NO_FORECAST, 0, 0, 0])
  expect(at(plan, 0, 6)[0]).not.toBe(NO_FORECAST)

  const grid = createWeatherGrid(plan)
  fillWeatherGrid(grid, plan, 0)
  const empty = grid.data.filter((value, i) => i % PARTS === 0 && value === NO_FORECAST)
  expect(empty).toHaveLength(grid.columns * grid.rows - heatmap.cells.length + 1)
})
