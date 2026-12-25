import { expect, test, type Page } from '@playwright/test'

import recording from '../src/test/recordings/sacramento-reno.json' with { type: 'json' }

const HOURS = recording.heatmap.hours.length
const TARGET_MS = 8

/** Opens the app with a recorded plan and a plain map, so that no test needs an outside service. */
async function openTrip(page: Page): Promise<string[]> {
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
  await page.route('**/api/trips/plan', (route) => route.fulfill({ json: recording }))

  await page.goto('/')
  await expect(page.locator('.map[data-ready=true]')).toBeVisible()
  await expect(slider(page)).toBeEnabled()
  await expect(page.locator('.truck')).toBeVisible()
  return requests
}

const slider = (page: Page) => page.getByRole('slider', { name: 'Hours after departure' })

/** The map without the slider under it. */
const mapPicture = (page: Page) => page.locator('.map').screenshot()

test('the slider changes the map and the time without asking the API', async ({ page }) => {
  const requests = await openTrip(page)
  expect(requests).toHaveLength(1)
  const atDeparture = await mapPicture(page)
  const truckStart = await page.locator('.truck').boundingBox()

  await slider(page).focus()
  await page.keyboard.press('ArrowRight')
  await expect(page.getByText('1 h after departure')).toBeVisible()
  await expect(slider(page)).toHaveAttribute('aria-valuetext', /^Sat 12:00 PM PST, Truck at mile/)
  expect(await page.locator('.truck').boundingBox()).not.toEqual(truckStart)
  await expect.poll(async () => (await mapPicture(page)).equals(atDeparture)).toBe(false)

  for (let hour = 2; hour < HOURS; hour++) await page.keyboard.press('ArrowRight')
  await expect(page.getByText('48 h after departure')).toBeVisible()
  await expect(page.getByText('Truck has arrived')).toBeVisible()

  for (const layer of ['Wind', 'Rain', 'Snow', 'Off', 'Risk']) {
    await page.getByRole('radio', { name: layer }).check({ force: true })
  }
  expect(requests).toHaveLength(1)
})

test('play moves through the hours until it is paused', async ({ page }) => {
  await openTrip(page)
  await page.getByRole('button', { name: 'Play' }).click()
  // Each hour shows only briefly, so wait for an hour that has been reached, not for one label.
  await expect.poll(async () => Number(await slider(page).inputValue())).toBeGreaterThanOrEqual(3)
  await page.getByRole('button', { name: 'Pause' }).click()
  const hour = await slider(page).inputValue()
  await page.waitForTimeout(1000)
  expect(await slider(page).inputValue()).toBe(hour)
})

test('moving the slider meets its speed target', async ({ page }) => {
  await openTrip(page)
  const session = await page.context().newCDPSession(page)
  await session.send('Performance.enable')
  const scripting = async () => {
    const { metrics } = await session.send('Performance.getMetrics')
    return (metrics.find(({ name }) => name === 'ScriptDuration')?.value ?? 0) * 1000
  }

  // One step for each frame is the fastest that a person can see.
  const before = await scripting()
  const frames = await slider(page).evaluate(async (input: HTMLInputElement) => {
    // React only sees a change that is made past its own copy of the value.
    const value = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')
    const steps = 4 * Number(input.max)
    for (let step = 1; step <= steps; step++) {
      value?.set?.call(input, String(step % (Number(input.max) + 1)))
      input.dispatchEvent(new Event('input', { bubbles: true }))
      await new Promise(requestAnimationFrame)
    }
    return steps
  })
  const average = ((await scripting()) - before) / frames
  console.log(`Scripting per frame: ${average.toFixed(2)} ms`)
  expect(average).toBeLessThan(TARGET_MS)
})
