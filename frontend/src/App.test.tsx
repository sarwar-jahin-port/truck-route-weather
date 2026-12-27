import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { beforeEach, expect, test, vi } from 'vitest'

import type { Plan } from './api/types'
import { App } from './App'
import { recordedPlan } from './test/plan'

// jsdom cannot draw the map. It is checked in a real browser.
vi.mock('./features/trip-map/TripMap', () => ({ default: () => null }))

type Answer = () => Promise<Response>

const ok = (body: unknown) => () => Promise.resolve(Response.json(body))
const refuse = (status: number, body: object) => () =>
  Promise.resolve(Response.json({ request_id: 'test', retryable: false, ...body }, { status }))

const DENVER = {
  name: 'Denver, Colorado',
  lat: 39.7392,
  lon: -104.9847,
  time_zone: 'America/Denver',
}

let answerPlan: Answer
let answerPlaces: Answer
let sent: unknown[]

beforeEach(() => {
  answerPlan = ok(recordedPlan)
  answerPlaces = ok({ places: [DENVER] })
  sent = []
  vi.stubGlobal('fetch', (url: string, options: RequestInit) => {
    if (url.startsWith('/api/places')) return answerPlaces()
    sent.push(JSON.parse(options.body as string))
    return answerPlan()
  })
})

function open() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <App />
    </QueryClientProvider>,
  )
}

const compare = () => screen.getByRole('button', { name: 'Find the safest route' })
const findRecommendation = () => screen.findByRole('region', { name: 'Via Carson City, Nevada' })

async function changed(change: (plan: Plan) => void) {
  const plan = structuredClone(recordedPlan)
  change(plan)
  answerPlan = ok(plan)
  open()
  await screen.findByRole('heading', { name: 'Routes, safest first' })
}

test('opens with a real trip and explains the recommendation', async () => {
  open()

  const sign = within(await findRecommendation())
  expect(sign.getByText('Arrive Sat 2:45 PM')).toBeTruthy()
  expect(sign.getByText('Severe miles: 0, against 25 on Fastest route.')).toBeTruthy()
  expect(sent).toMatchObject([{ load_weight_lb: 42_000, checkpoint_interval_miles: 25 }])
})

test('choosing another route shows its checkpoints', async () => {
  open()
  await findRecommendation()

  fireEvent.click(screen.getByRole('button', { name: 'Via Yuba City, California' }))

  const list = within(screen.getByRole('region', { name: 'Weather along route 3' }))
  const checkpoint = list.getByRole('button', { name: /^Mile 125.*Severe.*Snow$/ })
  expect(checkpoint.getAttribute('aria-expanded')).toBe('false')
  fireEvent.click(checkpoint)
  expect(checkpoint.getAttribute('aria-expanded')).toBe('true')
  expect(list.getByText(/^\d\.\d\d in\/h$/)).toBeTruthy()
})

test('finds a place with the keyboard and plans from there', async () => {
  open()
  await findRecommendation()

  const from = screen.getByRole('combobox', { name: 'From' })
  fireEvent.focus(from)
  fireEvent.change(from, { target: { value: 'denver' } })
  await screen.findByRole('option', { name: 'Denver, Colorado' })
  fireEvent.keyDown(from, { key: 'Enter' })
  fireEvent.change(screen.getByLabelText('Load (lb)'), { target: { value: '12,500' } })
  fireEvent.click(compare())

  await waitFor(() => {
    expect(sent.at(-1)).toMatchObject({
      origin: { name: 'Denver, Colorado', lat: 39.7392, lon: -104.9847 },
      load_weight_lb: 12_500,
    })
  })
  // The form makes room for the answer, and the focus moves there.
  await screen.findByRole('button', { name: /^Denver to Reno.*Change$/ })
  expect(document.activeElement?.textContent).toBe('Via Carson City, Nevada')
})

test('says when no place is found, and does not plan without one', async () => {
  answerPlaces = ok({ places: [] })
  open()
  await findRecommendation()

  const to = screen.getByRole('combobox', { name: 'To' })
  fireEvent.focus(to)
  fireEvent.change(to, { target: { value: 'nowhere at all' } })
  expect((await screen.findAllByText(/^Nothing found/)).length).toBeGreaterThan(0)
  fireEvent.change(screen.getByLabelText('Load (lb)'), { target: { value: '80001' } })
  fireEvent.click(compare())

  expect(screen.getByText('Choose a place from the list.')).toBeTruthy()
  expect(screen.getByText('Enter whole pounds, from 0 to 80,000.')).toBeTruthy()
  await waitFor(() => {
    expect(document.activeElement).toBe(to)
  })
  expect(sent).toHaveLength(1)
})

test('a failure keeps the last plan and can be retried', async () => {
  open()
  await findRecommendation()

  answerPlan = refuse(503, {
    code: 'weather_unavailable',
    message: 'The weather service is not answering.',
    retryable: true,
  })
  fireEvent.click(compare())
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toContain('The weather service is not answering.')
  expect(screen.getByRole('region', { name: 'Via Carson City, Nevada' })).toBeTruthy()

  answerPlan = ok(recordedPlan)
  fireEvent.click(screen.getByRole('button', { name: 'Try again' }))
  await waitFor(() => {
    expect(screen.queryByRole('alert')).toBeNull()
  })
})

test('a trip that cannot work offers no retry', async () => {
  answerPlan = refuse(422, { code: 'not_enough_routes', message: 'Only 2 routes exist.' })
  open()

  await screen.findByRole('alert')
  expect(screen.queryByRole('button', { name: 'Try again' })).toBeNull()
})

test('shows a problem found by the API beside its field', async () => {
  answerPlan = refuse(400, {
    code: 'invalid_input',
    message: 'Some values need to be corrected.',
    fields: { departure_local: 'This time has already passed at the origin.' },
  })
  open()

  const departure = await screen.findByLabelText(/^Departure/)
  await waitFor(() => {
    expect(departure.getAttribute('aria-invalid')).toBe('true')
  })
  expect(screen.getByText('This time has already passed at the origin.')).toBeTruthy()
})

test('explains a server that cannot be reached', async () => {
  answerPlan = () => Promise.reject(new TypeError('Failed to fetch'))
  open()

  expect((await screen.findByRole('alert')).textContent).toContain('cannot be reached')
})

test('explains an error page from in front of the API', async () => {
  answerPlan = () => Promise.resolve(new Response('<html>', { status: 502 }))
  open()

  expect((await screen.findByRole('alert')).textContent).toContain('not answering properly')
})

test('warns when no route is safe, and recommends none', async () => {
  await changed((plan) => {
    for (const route of plan.routes) route.miles_by_level.no_travel = 5
    plan.recommendation = { route_id: null, reasons: ['Every route has No Travel miles.'] }
  })

  expect(screen.getByRole('heading', { name: 'Do not travel: no safe route' })).toBeTruthy()
  expect(screen.queryByText('Recommended')).toBeNull()
})

test('a missing forecast is shown as Unknown, not as a safe or unsafe route', async () => {
  await changed((plan) => {
    for (const route of plan.routes) {
      route.average_risk = null
      route.miles_by_level = {
        low: 0,
        moderate: 0,
        high: 0,
        severe: 0,
        no_travel: 0,
        unknown: route.distance_miles,
      }
    }
    plan.recommendation = { route_id: null, reasons: ['There is no forecast for any route.'] }
  })

  expect(screen.getByRole('heading', { name: 'No route can be recommended' })).toBeTruthy()
  const miles = screen.getAllByRole('list', { name: 'Miles at each risk level' })
  expect(miles.map((list) => list.textContent)).toEqual([
    '?Unknown 162 mi',
    '?Unknown 132 mi',
    '?Unknown 164 mi',
  ])
})

test('suggests a better time to leave, and plans the trip for it', async () => {
  open()
  await findRecommendation()

  const advice = within(screen.getByRole('region', { name: 'When to leave' }))
  expect(advice.getByText(/^Leave 4 h later, Sat 3:00 PM/)).toBeTruthy()
  expect(advice.getByText(/High risk miles drop from 50 to 0/)).toBeTruthy()

  fireEvent.click(advice.getByRole('button', { name: 'Use this departure' }))
  await waitFor(() => {
    expect(sent.at(-1)).toMatchObject({
      departure_local: '2026-12-26T15:00:00',
      load_weight_lb: 42_000,
    })
  })
})

test.each([
  ['moderate', /^Your time is fine/],
  ['severe', /^Waiting does not help/],
] as const)('does not suggest waiting when nothing is better than %s', async (level, text) => {
  await changed(({ departures }) => {
    departures.first_without_severe = level === 'severe' ? null : 0
    departures.lowest_risk = 0
    for (const option of departures.options) option.worst_level = level
  })

  const advice = screen.getByRole('region', { name: 'When to leave' })
  expect(within(advice).getByText(text)).toBeTruthy()
  expect(within(advice).queryByRole('button', { name: 'Use this departure' })).toBeNull()
})

test('says how old a stale forecast is', async () => {
  await changed((plan) => {
    plan.weather.is_stale = true
    plan.weather.fetched_at = new Date(Date.now() - 3 * 3_600_000).toISOString()
  })

  expect(screen.getByText(/uses data from 3 h ago/)).toBeTruthy()
})
