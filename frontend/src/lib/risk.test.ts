import { expect, test } from 'vitest'

import type { Checkpoint } from '../api/types'
import { recordedPlan } from '../test/plan'
import { describeCauses, LEVEL_ORDER, stretchesOf, worstCheckpoint } from './risk'

test.each(recordedPlan.routes)('stretches of $name have the miles the API counted', (route) => {
  const stretches = stretchesOf(route)

  for (const level of LEVEL_ORDER) {
    const miles = stretches
      .filter((stretch) => stretch.level === level)
      .reduce((sum, { fromMile, toMile }) => sum + toMile - fromMile, 0)
    // The API rounds each number to a tenth.
    expect(Math.abs(miles - route.miles_by_level[level])).toBeLessThan(0.11)
  }
})

test.each([
  [[], ''],
  [['snow'], 'Snow'],
  [['wind', 'rain'], 'Wind and rain'],
  [['load'], 'Load in wind'],
])('describes the causes %j as "%s"', (causes, text) => {
  expect(describeCauses({ causes } as unknown as Checkpoint)).toBe(text)
})

test('finds the first checkpoint with the worst weather', () => {
  const [route] = recordedPlan.routes
  if (!route) throw new Error('The recording has no route')
  expect(worstCheckpoint(route)).toMatchObject({ checkpoint: { level: 'severe' }, cause: 'snow' })

  const calm = route.checkpoints.map((checkpoint) => ({ ...checkpoint, level: 'low' as const }))
  expect(worstCheckpoint({ ...route, checkpoints: calm })).toBeNull()
  const unknown = calm.map((checkpoint) => ({ ...checkpoint, level: 'unknown' as const }))
  expect(worstCheckpoint({ ...route, checkpoints: unknown })).toBeNull()
})
