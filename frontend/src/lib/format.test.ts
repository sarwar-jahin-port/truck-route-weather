import { expect, test } from 'vitest'

import {
  formatAge,
  formatDuration,
  formatInches,
  formatMiles,
  formatTime,
  formatWind,
  zoneName,
} from './format'

test.each([
  [0, '0 mi'],
  [0.4, 'under 1 mi'],
  [1234.5, '1,235 mi'],
])('formats %d miles', (miles, text) => {
  expect(formatMiles(miles)).toBe(text)
})

test.each([
  [59 * 60, '59 min'],
  [3600, '1 h'],
  [3599, '1 h'],
  [9420, '2 h 37 min'],
])('formats %d seconds', (seconds, text) => {
  expect(formatDuration(seconds)).toBe(text)
})

test('shows a moment on the clocks of the place', () => {
  const moment = '2026-12-26T21:05:00Z'

  expect(formatTime(moment, 'America/Los_Angeles')).toBe('Sat 1:05 PM')
  expect(zoneName(moment, 'America/Los_Angeles')).toBe('PST')
  expect(formatTime(moment, 'Asia/Dhaka')).toBe('Sun 3:05 AM')
})

test.each([
  [null, 'Unknown'],
  [0, 'None'],
  [0.004, 'Trace'],
  [1.6, '1.60 in/h'],
])('formats %s inches an hour', (inches, text) => {
  expect(formatInches(inches)).toBe(text)
})

test.each([
  [null, 90, 'Unknown'],
  [15.4, 225, '15 mph from SW'],
  [15.4, 359, '15 mph from N'],
  [15.4, null, '15 mph'],
  [0.2, 90, '0 mph'],
])('formats wind of %s mph from %s degrees', (mph, degrees, text) => {
  expect(formatWind(mph, degrees)).toBe(text)
})

test.each([
  ['2026-12-26T11:18:00Z', '42 min'],
  ['2026-12-26T08:50:00Z', '3 h'],
  ['2026-12-26T12:00:30Z', '0 min'],
])('gives the age of %s', (moment, text) => {
  expect(formatAge(moment, new Date('2026-12-26T12:00:00Z'))).toBe(text)
})
