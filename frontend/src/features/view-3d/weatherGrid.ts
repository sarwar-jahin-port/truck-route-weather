import type { Plan } from '../../api/types'

/** Numbers for each cell: rain, snow, and how fast the air moves east and north, in mph. */
const PARTS = 4
/** In place of rain, where there is no forecast. */
export const NO_FORECAST = -1

/** The forecast for one hour as a picture that the graphics card can look places up in. */
export interface WeatherGrid {
  /** Centre of the first cell, in the south-west corner. */
  west: number
  south: number
  cellDegrees: number
  columns: number
  rows: number
  /** Rows from south to north. */
  data: Float32Array
}

export function createWeatherGrid(plan: Plan): WeatherGrid {
  const { cells, cell_degrees: cellDegrees } = plan.heatmap
  const lons = cells.map(([lon]) => lon ?? 0)
  const lats = cells.map(([, lat]) => lat ?? 0)
  const west = Math.min(...lons)
  const south = Math.min(...lats)
  const columns = Math.round((Math.max(...lons) - west) / cellDegrees) + 1
  const rows = Math.round((Math.max(...lats) - south) / cellDegrees) + 1
  const data = new Float32Array(columns * rows * PARTS)
  return { west, south, cellDegrees, columns, rows, data }
}

/** Puts one hour of the forecast in the grid. A cell with any part missing counts as Unknown. */
export function fillWeatherGrid(grid: WeatherGrid, plan: Plan, hour: number): void {
  const { heatmap } = plan
  const { west, south, cellDegrees, columns, data } = grid
  for (let at = 0; at < data.length; at += PARTS) data.set([NO_FORECAST, 0, 0, 0], at)

  heatmap.cells.forEach(([lon = 0, lat = 0], cell) => {
    const rain = heatmap.rain_inches_per_hour[hour]?.[cell] ?? null
    const snow = heatmap.snow_inches_per_hour[hour]?.[cell] ?? null
    const wind = heatmap.wind_mph[hour]?.[cell] ?? null
    const from = heatmap.wind_from_degrees[hour]?.[cell] ?? null
    if (rain === null || snow === null || wind === null || from === null) return
    // Forecasts name the direction that wind comes from. It blows the opposite way.
    const angle = (from * Math.PI) / 180
    const column = Math.round((lon - west) / cellDegrees)
    const row = Math.round((lat - south) / cellDegrees)
    data.set(
      [rain, snow, -wind * Math.sin(angle), -wind * Math.cos(angle)],
      (row * columns + column) * PARTS,
    )
  })
}
