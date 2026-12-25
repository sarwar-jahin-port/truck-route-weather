import { expect, test } from 'vitest'

import { recordedPlan } from '../../test/plan'
import { labelPositions, linesByLevel } from './geometry'

test.each(recordedPlan.routes)('the coloured pieces of $name join into the whole line', (route) => {
  const pieces = linesByLevel(route).features.map(({ geometry }) => geometry.coordinates)

  expect(pieces.length).toBeGreaterThan(5)
  expect(pieces[0]?.[0]).toEqual(route.line[0])
  pieces.slice(1).forEach((piece, i) => {
    expect(piece[0]).toEqual(pieces[i]?.at(-1))
  })
  const [lon, lat] = pieces.at(-1)?.at(-1) ?? []
  expect(lon).toBeCloseTo(route.line.at(-1)?.[0] ?? 0, 6)
  expect(lat).toBeCloseTo(route.line.at(-1)?.[1] ?? 0, 6)
  // Every point of the line is still there, with one more at each cut.
  expect(pieces.flat().length).toBe(route.line.length + 2 * (pieces.length - 1))
})

test.each(recordedPlan.routes)('each checkpoint of $name is on a piece of its level', (route) => {
  const { features } = linesByLevel(route)

  for (const { lon, lat, level } of route.checkpoints) {
    const distances = features.map(({ properties, geometry }) => ({
      level: properties.level,
      distance: Math.min(
        ...geometry.coordinates.map((point) =>
          Math.hypot((point[0] ?? 0) - lon, (point[1] ?? 0) - lat),
        ),
      ),
    }))
    const own = Math.min(...distances.filter((d) => d.level === level).map((d) => d.distance))
    expect(own).toBeLessThan(0.05) // About 3 miles, because points are far apart on straight roads.
  }
})

test('each number is on its own route, away from the others', () => {
  const { routes } = recordedPlan
  const positions = labelPositions(routes)

  positions.forEach((position, index) => {
    const onRoute = routes.map(({ line }) =>
      line.some(([lon, lat]) => lon === position[0] && lat === position[1]),
    )
    expect(onRoute).toEqual(routes.map((_, i) => i === index))
  })
})
