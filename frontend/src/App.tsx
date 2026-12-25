import { useQuery } from '@tanstack/react-query'
import { lazy, Suspense, useEffect, useRef, useState } from 'react'

import { ApiError, planTrip } from './api/client'
import type { Place, Plan, Trip } from './api/types'
import { CheckpointList } from './features/route-comparison/CheckpointList'
import { Recommendation } from './features/route-comparison/Recommendation'
import { RiskRules } from './features/route-comparison/RiskRules'
import { RouteCard } from './features/route-comparison/RouteCard'
import { formatLocal, nextDeparture } from './features/trip-form/departure'
import { TripForm } from './features/trip-form/TripForm'
import { Legend } from './features/trip-map/Legend'
import { formatAge } from './lib/format'

// The map library is large, so the form and the plan do not wait for it.
const TripMap = lazy(() => import('./features/trip-map/TripMap'))

const SLOW_MS = 10_000
// As in styles.css, where the panel moves beside the map.
const WIDE_SCREEN_PX = 720

// A short trip over a mountain pass, planned with live data when the page opens.
const SACRAMENTO: Place = {
  name: 'Sacramento, California',
  lat: 38.5816,
  lon: -121.4944,
  time_zone: 'America/Los_Angeles',
}
const RENO: Place = {
  name: 'Reno, Nevada',
  lat: 39.5296,
  lon: -119.8138,
  time_zone: 'America/Los_Angeles',
}

interface Shown {
  plan: Plan
  trip: Trip
  routeId: string
  checkpoint: number | null
}

export function App() {
  const [request, setRequest] = useState<{ trip: Trip; attempt: number }>(() => ({
    trip: {
      origin: SACRAMENTO,
      destination: RENO,
      departureLocal: nextDeparture(SACRAMENTO.time_zone, new Date()),
      loadLb: 42_000,
      intervalMiles: 25,
    },
    attempt: 0,
  }))
  // A phone has no room for both the form and the answer.
  const [isEditing, setIsEditing] = useState(() => window.innerWidth >= WIDE_SCREEN_PX)
  // Kept apart from the request, so a failure leaves the last real plan on the page.
  const [shown, setShown] = useState<Shown | null>(null)
  const results = useRef<HTMLDivElement>(null)

  const { data, error, isFetching } = useQuery({
    queryKey: ['plan', request],
    queryFn: ({ signal }) => planTrip(request.trip, signal),
    staleTime: Infinity,
    gcTime: 0,
    retry: false,
  })
  if (data && data !== shown?.plan) {
    const best = data.recommendation.route_id ?? data.routes[0]?.id ?? ''
    setShown({ plan: data, trip: request.trip, routeId: best, checkpoint: null })
    if (request.attempt) setIsEditing(false)
  }

  // After a request by the user, continue from the answer.
  const plan = shown?.plan
  useEffect(() => {
    if (plan && request.attempt)
      results.current?.querySelector<HTMLElement>('#recommendation')?.focus()
    // Only a new plan moves the focus, not a new request.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [plan])

  function submit(trip: Trip) {
    setRequest(({ attempt }) => ({ trip, attempt: attempt + 1 }))
  }

  const trip = shown?.trip ?? request.trip
  const apiError = error instanceof ApiError ? error : null
  const route = plan?.routes.find(({ id }) => id === shown?.routeId)
  return (
    <div className="app">
      <main className="panel">
        <header>
          <h1>Truck Route Weather</h1>
          <p>Know the weather before you reach it.</p>
        </header>

        {isEditing ? (
          <TripForm
            initial={request.trip}
            isPlanning={isFetching}
            apiErrors={apiError?.fields ?? {}}
            onSubmit={submit}
          />
        ) : (
          <div className="trip-summary">
            <div>
              <p>
                <b>
                  {trip.origin.name} to {trip.destination.name}
                </b>
              </p>
              <p>
                {formatLocal(trip.departureLocal)}, {trip.loadLb.toLocaleString('en-US')} lb, every{' '}
                {trip.intervalMiles} mi
              </p>
            </div>
            <button
              type="button"
              onClick={() => {
                setIsEditing(true)
              }}
            >
              Change trip
            </button>
          </div>
        )}

        {isFetching && <Progress key={request.attempt} />}
        {error && !isFetching && (
          <div className="message message-error" role="alert">
            <p>
              <b>This trip could not be planned.</b> {error.message}
              {shown && ' The previous plan is still shown below.'}
            </p>
            {apiError?.retryable && (
              <button
                type="button"
                onClick={() => {
                  submit(request.trip)
                }}
              >
                Try again
              </button>
            )}
          </div>
        )}

        {shown && plan && (
          <div className="results" ref={results} data-outdated={isFetching}>
            {plan.weather.is_stale && (
              <p className="message" role="status">
                <b>Older forecast.</b> The weather service is not answering, so this uses data from{' '}
                {formatAge(plan.weather.fetched_at, new Date())} ago.
              </p>
            )}
            <Recommendation plan={plan} />
            <section aria-labelledby="routes">
              <h2 id="routes">Routes, safest first</h2>
              <ol className="route-cards">
                {plan.routes.map((option) => (
                  <RouteCard
                    key={option.id}
                    route={option}
                    plan={plan}
                    isSelected={option === route}
                    onSelect={() => {
                      setShown({ ...shown, routeId: option.id, checkpoint: null })
                    }}
                  />
                ))}
              </ol>
            </section>
            {route && (
              <CheckpointList
                route={route}
                selected={shown.checkpoint}
                onSelect={(checkpoint) => {
                  setShown({ ...shown, checkpoint })
                }}
              />
            )}
            <RiskRules legend={plan.legend} />
          </div>
        )}
        <footer>
          Forecasts can be wrong. Check road conditions and use your own judgement before driving.
        </footer>
      </main>

      <section className="map-area" aria-label="Map of the routes">
        <Suspense>
          <TripMap
            plan={plan ?? null}
            routeId={shown?.routeId ?? null}
            checkpoint={shown?.checkpoint ?? null}
            onSelectRoute={(routeId) => {
              if (shown && routeId !== shown.routeId)
                setShown({ ...shown, routeId, checkpoint: null })
            }}
            onSelectCheckpoint={(checkpoint) => {
              if (shown) setShown({ ...shown, checkpoint })
            }}
          />
        </Suspense>
        <Legend />
      </section>
    </div>
  )
}

function Progress() {
  const [isSlow, setIsSlow] = useState(false)
  useEffect(() => {
    const timer = setTimeout(() => {
      setIsSlow(true)
    }, SLOW_MS)
    return () => {
      clearTimeout(timer)
    }
  }, [])
  return (
    <div className="message progress" role="status">
      <span className="spinner" aria-hidden="true" />
      <p>
        Finding three routes and the weather along each one.
        {isSlow && ' This is taking longer than usual, but it is still working.'}
      </p>
    </div>
  )
}
