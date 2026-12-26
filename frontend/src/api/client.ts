import type { ErrorBody, Place, Plan, Trip } from './types'

const baseUrl = import.meta.env.VITE_API_BASE_URL ?? ''

/** A refusal from the API, or a failure to reach it. The message can be shown to the user. */
export class ApiError extends Error {
  readonly retryable: boolean
  /** Messages for single fields, by the API's field names. */
  readonly fields: Record<string, string>

  constructor(message: string, retryable: boolean, fields: Record<string, string> = {}) {
    super(message)
    this.name = 'ApiError'
    this.retryable = retryable
    this.fields = fields
  }
}

export async function searchPlaces(query: string, signal: AbortSignal): Promise<Place[]> {
  const search = new URLSearchParams({ q: query })
  const body = await request<{ places: Place[] }>(`/api/places?${search.toString()}`, { signal })
  return body.places
}

export function planTrip(trip: Trip, signal: AbortSignal): Promise<Plan> {
  return request<Plan>('/api/trips/plan', {
    signal,
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      origin: position(trip.origin),
      destination: position(trip.destination),
      departure_local: trip.departureLocal,
      load_weight_lb: trip.loadLb,
      checkpoint_interval_miles: trip.intervalMiles,
    }),
  })
}

function position({ name, lat, lon }: Place) {
  return { name, lat, lon }
}

async function request<Body>(path: string, options: RequestInit): Promise<Body> {
  let response: Response
  try {
    response = await fetch(baseUrl + path, options)
  } catch (error) {
    if (options.signal?.aborted) throw error
    throw new ApiError('The server cannot be reached. Check your connection.', true)
  }
  if (response.ok) return (await response.json()) as Body
  throw await readError(response)
}

async function readError(response: Response): Promise<ApiError> {
  try {
    const body = (await response.json()) as ErrorBody
    if (body.message) return new ApiError(body.message, body.retryable, body.fields)
  } catch {
    // The answer came from something in front of the API, such as the host's own error page.
  }
  return new ApiError('The server is not answering properly.', true)
}
