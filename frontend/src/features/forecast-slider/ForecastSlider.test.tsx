import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'

import { recordedPlan } from '../../test/plan'
import { ForecastSlider } from './ForecastSlider'

const best = recordedPlan.routes[0]
const props = {
  map: null,
  plan: recordedPlan,
  routeId: best?.id ?? '',
  checkpoint: null,
  is3D: false,
  onProblem3D: () => undefined,
}

beforeEach(() => {
  vi.useFakeTimers()
})

afterEach(() => {
  cleanup()
  vi.useRealTimers()
})

const slider = () => screen.getByRole<HTMLInputElement>('slider')
const press = (name: string) => fireEvent.click(screen.getByRole('button', { name }))
const pass = (ms: number) => {
  act(() => {
    vi.advanceTimersByTime(ms)
  })
}

test('starts at departure and says the date, the time and where the truck is', () => {
  render(<ForecastSlider {...props} />)
  expect(slider().valueAsNumber).toBe(0)
  expect(slider().max).toBe('48')
  expect(slider().getAttribute('aria-valuetext')).toBe('Sat 11:00 AM PST, Truck at mile 0')

  fireEvent.change(slider(), { target: { value: '30' } })
  expect(screen.getByText('30 h after departure')).toBeTruthy()
  expect(slider().getAttribute('aria-valuetext')).toBe('Sun 5:00 PM PST, Truck has arrived')
})

test('plays to the last hour, stops there, and starts again from departure', () => {
  render(<ForecastSlider {...props} />)
  fireEvent.change(slider(), { target: { value: '46' } })
  press('Play')
  pass(5000)
  expect(slider().valueAsNumber).toBe(48)
  press('Play')
  expect(slider().valueAsNumber).toBe(0)
})

test('moving the slider by hand stops playing', () => {
  render(<ForecastSlider {...props} />)
  press('Play')
  fireEvent.change(slider(), { target: { value: '10' } })
  pass(5000)
  expect(slider().valueAsNumber).toBe(10)
})

test('a chosen checkpoint moves the slider to its arrival, and a new plan to departure', () => {
  const { rerender } = render(<ForecastSlider {...props} />)
  rerender(<ForecastSlider {...props} checkpoint={(best?.checkpoints.length ?? 0) - 1} />)
  expect(slider().valueAsNumber).toBe(3) // It arrives after 2 h 37 min.

  rerender(<ForecastSlider {...props} plan={{ ...recordedPlan }} />)
  expect(slider().valueAsNumber).toBe(0)
})

test('choosing one kind of weather shows where its levels start', () => {
  render(<ForecastSlider {...props} />)
  expect(screen.queryByText(/in\/h/)).toBeNull()
  fireEvent.click(screen.getByRole('radio', { name: 'Snow' }))
  expect(screen.getByText('from 0.5 in/h')).toBeTruthy()
  expect(screen.getByText('over 3 in/h')).toBeTruthy()
})

test('cannot be used before there is a plan', () => {
  render(<ForecastSlider {...props} plan={null} />)
  expect(slider().disabled).toBe(true)
  expect(screen.getByText('Waiting for a trip')).toBeTruthy()
})
