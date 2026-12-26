import { expect, type Page } from '@playwright/test'

import recording from '../src/test/recordings/sacramento-reno.json' with { type: 'json' }

export const HOURS = recording.heatmap.hours.length

/** Opens the app with a recorded plan and a plain map, so that no test needs an outside service. */
export async function openTrip(page: Page): Promise<string[]> {
  const requests: string[] = []
  page.on('request', (request) => {
    if (new URL(request.url()).pathname.startsWith('/api')) requests.push(request.url())
  })
  await page.route('https://tiles.openfreemap.org/**', (route) =>
    route.request().url().includes('/styles/')
      ? route.fulfill({
          json: {
            version: 8,
            sources: {},
            glyphs: 'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf',
            layers: [{ id: 'land', type: 'background', paint: { 'background-color': '#eeeeee' } }],
          },
        })
      : route.fulfill({ body: '' }),
  )
  await page.route('https://s3.amazonaws.com/**', (route) => route.abort())
  await page.route('**/api/trips/plan', (route) => route.fulfill({ json: recording }))

  await page.goto('/')
  await expect(page.locator('.map[data-ready=true]')).toBeVisible()
  await expect(slider(page)).toBeEnabled()
  await expect(page.locator('.truck')).toBeVisible()
  return requests
}

export const slider = (page: Page) => page.getByRole('slider', { name: 'Hours after departure' })

/** The map without the slider under it, and without texts that come and go by themselves. */
export const mapPicture = (page: Page) =>
  page.locator('.map').screenshot({
    style: '.maplibregl-ctrl-attrib, .view-note { visibility: hidden }',
  })

/** The map once it has stopped moving. */
export async function steadyPicture(page: Page): Promise<Buffer> {
  let last = await mapPicture(page)
  await expect
    .poll(async () => {
      const before = last
      last = await mapPicture(page)
      return last.equals(before)
    })
    .toBe(true)
  return last
}
