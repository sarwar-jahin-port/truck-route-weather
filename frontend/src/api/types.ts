import type { components } from './schema'

type Schemas = components['schemas']

export type Place = Schemas['PlaceOutput']
export type Plan = Schemas['PlanOutput']
export type Route = Schemas['RouteOutput']
export type Departure = Schemas['DepartureOutput']
export type Checkpoint = Schemas['CheckpointOutput']
export type Legend = Schemas['LegendOutput']
export type Level = Checkpoint['level']
export type ErrorBody = Schemas['ErrorOutput']

export type CheckpointInterval = 10 | 25 | 50

export interface Trip {
  origin: Place
  destination: Place
  /** Date and time on the clocks at the origin, such as 2026-12-27T06:00. */
  departureLocal: string
  loadLb: number
  intervalMiles: CheckpointInterval
}
