import { expect, test } from 'vitest'

import { formatLocal, nextDeparture } from './departure'

test.each([
  ['2026-12-27T14:01:00Z', 'America/New_York', '2026-12-27T09:15'],
  ['2026-12-27T14:15:00Z', 'America/New_York', '2026-12-27T09:15'],
  ['2026-12-27T23:50:00Z', 'Asia/Dhaka', '2026-12-28T06:00'],
  ['2026-12-28T04:50:00Z', 'America/New_York', '2026-12-28T00:00'],
])('after %s, the next departure in %s is %s', (now, timeZone, expected) => {
  expect(nextDeparture(timeZone, new Date(now))).toBe(expected)
})

test('writes a local time without moving it to another time zone', () => {
  expect(formatLocal('2026-12-27T06:00')).toBe('Sun, Dec 27, 6:00 AM')
})
