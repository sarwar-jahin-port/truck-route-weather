import { expect, test } from 'vitest'

import { FrameWatch } from './frameWatch'

/** Draws frames at a steady rate, and returns when the watch gives up, if it does. */
function draw(watch: FrameWatch, rate: number, from: number, seconds: number): number | null {
  for (let now = from; now <= from + seconds * 1000; now += 1000 / rate) {
    if (watch.frame(now)) return now
  }
  return null
}

test.each([60, 30, 24])('%i frames a second are enough', (rate) => {
  expect(draw(new FrameWatch(), rate, 0, 60)).toBeNull()
})

test.each([15, 5, 0.5])('gives up when the rate stays at %f frames a second', (rate) => {
  const end = draw(new FrameWatch(), rate, 0, 20)
  expect(end).toBeGreaterThanOrEqual(8000)
  expect(end).toBeLessThanOrEqual(12_000)
})

test('a slow start or a short slow moment is not a reason to give up', () => {
  const watch = new FrameWatch()
  expect(draw(watch, 5, 0, 3.9)).toBeNull()
  expect(draw(watch, 60, 4000, 10)).toBeNull()
  expect(draw(watch, 10, 14_100, 2.5)).toBeNull()
  expect(draw(watch, 60, 16_700, 10)).toBeNull()
})

test('time without frames does not count as slow', () => {
  const watch = new FrameWatch()
  expect(draw(watch, 60, 0, 10)).toBeNull()
  watch.pause()
  expect(draw(watch, 60, 100_000, 10)).toBeNull()
})
