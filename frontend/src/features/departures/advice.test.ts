import { expect, test } from 'vitest'

import type { Departure } from '../../api/types'
import { recordedPlan } from '../../test/plan'
import { describeGain, describeWait, suggested } from './advice'

const [now, later] = recordedPlan.departures.options
if (!now || !later) throw new Error('The recording has no departures')

const NONE = { low: 0, moderate: 0, high: 0, severe: 0, no_travel: 0, unknown: 0 }
const leaving = (miles: Partial<Departure['miles_by_level']>): Departure => ({
  ...now,
  miles_by_level: { ...NONE, ...miles },
})

test.each([
  [null, 0, 0],
  [null, 30, 30],
  [0, 4, 4],
  [9, 20, 9],
])(
  'with no severe weather from %s and the lowest risk at %s, suggests %s',
  (first, lowest, best) => {
    expect(suggested({ options: [], first_without_severe: first, lowest_risk: lowest })).toBe(best)
  },
)

test('says how long the wait is', () => {
  expect(describeWait(now, now)).toBe('Your time')
  expect(describeWait(now, later)).toBe('1 h later')
})

test.each([
  [{ no_travel: 20, severe: 5 }, { severe: 50 }, 'No Travel miles drop from 20 to 0'],
  [{ severe: 84, high: 5 }, { high: 90 }, 'Severe miles drop from 84 to 0'],
  [{ unknown: 30 }, {}, 'Severe or Unknown miles drop from 30 to 0'],
  [{ high: 1200 }, { high: 10 }, 'High risk miles drop from 1,200 to 10'],
  // The whole forecast is known later, but it is worse. That is no gain in miles.
  [{ unknown: 10 }, { severe: 50 }, ''],
  [{ moderate: 50 }, { low: 50 }, ''],
])('from %o to %o', (before, after, text) => {
  expect(describeGain(leaving(before), leaving(after))).toBe(text)
})
