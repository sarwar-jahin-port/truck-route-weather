import { expect, test } from 'vitest'

import type { Route } from '../../api/types'
import { recordedPlan } from '../../test/plan'
import { labelPositions, linesByLevel, truckAt } from './geometry'

test.each(recordedPlan.routes)('the coloured pieces of $name join into the whole line', (route) => {
  const pieces = linesByLevel(route).features.map(({ geometry }) => geometry.coordinates)

  expect(pieces.length).toBeGreaterThanOrEqual(5)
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

test.each(recordedPlan.routes)('the truck reaches each checkpoint of $name on time', (route) => {
  for (const { eta, mile, lon, lat } of route.checkpoints.slice(0, -1)) {
    const truck = truckAt(route, Date.parse(eta))
    expect(truck.mile).toBeCloseTo(mile, 6)
    expect(truck.hasArrived).toBe(false)
    expect(Math.hypot(truck.position[0] - lon, truck.position[1] - lat)).toBeLessThan(0.02)
  }
})

test('the truck waits at the start, moves between checkpoints and stays at the end', () => {
  const route = recordedPlan.routes[0]
  const [first, second] = route?.checkpoints ?? []
  if (!route || !first || !second) throw new Error('The recording has no route')
  const early = Date.parse(first.eta) - 60_000
  expect(truckAt(route, early)).toMatchObject({
    mile: 0,
    position: route.line[0],
    hasArrived: false,
  })

  const halfway = (Date.parse(first.eta) + Date.parse(second.eta)) / 2
  expect(truckAt(route, halfway).mile).toBeCloseTo(second.mile / 2, 1)

  const late = truckAt(route, Date.parse('2026-12-28T00:00:00Z'))
  expect(late).toMatchObject({
    mile: route.distance_miles,
    position: route.line.at(-1),
    hasArrived: true,
  })
})

test('the truck faces the way the road goes', () => {
  // Sacramento to Reno goes north-east.
  for (const route of recordedPlan.routes) {
    const [from, to] = [route.checkpoints[0], route.checkpoints.at(-1)]
    const middle = (Date.parse(from?.eta ?? '') + Date.parse(to?.eta ?? '')) / 2
    for (const time of [0, middle, Infinity]) {
      const { heading } = truckAt(route, time)
      expect(heading).toBeGreaterThanOrEqual(0)
      expect(heading).toBeLessThan(360)
    }
  }
  const line = [
    [-100, 40],
    [-99, 40],
    [-99, 39],
  ]
  const checkpoints = [
    { mile: 0, eta: '2026-12-26T00:00:00Z' },
    { mile: 122, eta: '2026-12-26T02:00:00Z' },
  ]
  const corner = { line, checkpoints, distance_miles: 122 } as unknown as Route
  const at = (time: string) => truckAt(corner, Date.parse(time)).heading
  expect(at('2026-12-26T00:00:00Z')).toBeCloseTo(90, 0)
  expect(at('2026-12-26T00:30:00Z')).toBeCloseTo(90, 0)
  expect(at('2026-12-26T01:30:00Z')).toBeCloseTo(180, 0)
  expect(at('2026-12-26T02:00:00Z')).toBeCloseTo(180, 0)
})
