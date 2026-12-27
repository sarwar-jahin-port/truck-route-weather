import { useRef, useState, type SubmitEvent } from 'react'

import type { CheckpointInterval, Place, Trip } from '../../api/types'
import { zoneName } from '../../lib/format'
import { nextDeparture } from './departure'
import { PlaceField } from './PlaceField'

const INTERVALS: readonly CheckpointInterval[] = [10, 25, 50]
const MAX_LOAD_LB = 80_000

type Errors = Partial<Record<'origin' | 'destination' | 'departure' | 'load', string>>

interface Props {
  initial: Trip
  isPlanning: boolean
  /** Problems the API found, by its own field names. */
  apiErrors: Record<string, string>
  onSubmit: (trip: Trip) => void
}

export function TripForm({ initial, isPlanning, apiErrors, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | null>(initial.origin)
  const [destination, setDestination] = useState<Place | null>(initial.destination)
  const [departure, setDeparture] = useState(initial.departureLocal)
  const [isDepartureChosen, setIsDepartureChosen] = useState(false)
  const [load, setLoad] = useState(initial.loadLb.toLocaleString('en-US'))
  const [intervalMiles, setIntervalMiles] = useState(initial.intervalMiles)
  const [errors, setErrors] = useState<Errors>({})
  const form = useRef<HTMLFormElement>(null)

  function changeOrigin(place: Place | null) {
    setOrigin(place)
    // "Now" is a different time on the clocks of another place.
    if (place && !isDepartureChosen) setDeparture(nextDeparture(place.time_zone, new Date()))
  }

  function submit(event: SubmitEvent) {
    event.preventDefault()
    const loadLb = Number(load.replaceAll(',', '').trim() || NaN)
    const found: Errors = {}
    if (!origin) found.origin = 'Choose a place from the list.'
    if (!destination) found.destination = 'Choose a place from the list.'
    if (origin && destination && origin.lat === destination.lat && origin.lon === destination.lon)
      found.destination = 'Choose a different place from the origin.'
    if (!departure) found.departure = 'Enter a date and time.'
    if (!Number.isInteger(loadLb) || loadLb < 0 || loadLb > MAX_LOAD_LB)
      found.load = 'Enter whole pounds, from 0 to 80,000.'
    setErrors(found)

    if (Object.keys(found).length || !origin || !destination) {
      // After the messages are on the page, move to the first field that needs a correction.
      requestAnimationFrame(() => {
        form.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus()
      })
      return
    }
    onSubmit({ origin, destination, departureLocal: departure, loadLb, intervalMiles })
  }

  const departureError = errors.departure ?? apiErrors.departure_local
  const loadError = errors.load ?? apiErrors.load_weight_lb
  return (
    <form className="trip-form" ref={form} onSubmit={submit} noValidate>
      <div className="places">
        <PlaceField
          label="From"
          value={origin}
          error={errors.origin ?? apiErrors.origin}
          onChange={changeOrigin}
        />
        <PlaceField
          label="To"
          value={destination}
          error={errors.destination ?? apiErrors.destination}
          onChange={setDestination}
        />
        <button
          type="button"
          className="swap"
          aria-label="Swap origin and destination"
          onClick={() => {
            changeOrigin(destination)
            setDestination(origin)
          }}
        >
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M8 4v15m0 0-4-4m4 4 4-4M16 20V5m0 0-4 4m4-4 4 4" />
          </svg>
        </button>
      </div>

      <div className="field-row">
        <div className="field">
          <label htmlFor="departure">
            Departure
            {origin && <span> ({zoneName(new Date().toISOString(), origin.time_zone)})</span>}
          </label>
          <input
            id="departure"
            type="datetime-local"
            value={departure}
            aria-invalid={Boolean(departureError)}
            aria-describedby={departureError ? 'departure-error' : undefined}
            onChange={(event) => {
              setDeparture(event.target.value)
              setIsDepartureChosen(true)
            }}
          />
          {departureError && (
            <p id="departure-error" className="field-error">
              {departureError}
            </p>
          )}
        </div>
        <div className="field load-field">
          <label htmlFor="load">Load (lb)</label>
          <input
            id="load"
            type="text"
            inputMode="numeric"
            autoComplete="off"
            value={load}
            aria-invalid={Boolean(loadError)}
            aria-describedby={loadError ? 'load-error' : undefined}
            onChange={(event) => {
              setLoad(event.target.value)
            }}
          />
          {!loadError && <p className="field-hint">0 if empty</p>}
          {loadError && (
            <p id="load-error" className="field-error">
              {loadError}
            </p>
          )}
        </div>
      </div>

      <fieldset className="interval">
        <legend>Check the weather every</legend>
        <div className="segments">
          {INTERVALS.map((miles) => (
            <label key={miles}>
              <input
                type="radio"
                name="interval"
                checked={miles === intervalMiles}
                onChange={() => {
                  setIntervalMiles(miles)
                }}
              />
              <span>{miles} mi</span>
            </label>
          ))}
        </div>
      </fieldset>

      <button type="submit" className="primary" disabled={isPlanning}>
        {isPlanning ? 'Planning…' : 'Find the safest route'}
      </button>
    </form>
  )
}
