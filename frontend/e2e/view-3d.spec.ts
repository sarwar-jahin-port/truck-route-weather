import { expect, test, type Page } from '@playwright/test'

import { mapPicture, openTrip, slider, steadyPicture } from './trip'

// Small, because the tests may have to draw without a graphics card.
test.use({ viewport: { width: 720, height: 320 } })

const choose = (page: Page, view: '2D' | '3D') =>
  page.getByRole('radio', { name: view }).check({ force: true })
const note = (page: Page, text: string) => page.locator('.view-note', { hasText: text })
/** Waits until the 2D truck is where it was before. */
const isBackAt = (page: Page, place: Place) =>
  expect.poll(() => page.locator('.truck').boundingBox()).toEqual(place)
type Place = Awaited<ReturnType<typeof truckPlace>>
async function truckPlace(page: Page) {
  await steadyPicture(page)
  return page.locator('.truck').boundingBox()
}
const library = /\/scene-[^/]+\.js$/

/**
 * Gives the 3D code a clock on which every frame is on time. Without a graphics card, as on
 * GitHub, it would rightly find the device too slow and return to 2D during a test.
 */
const drawOnTime = (page: Page) =>
  page.route(library, async (route) => {
    const response = await route.fetch()
    const clock = 'let testTime = 0; const performance = { now: () => (testTime += 16) };'
    await route.fulfill({ response, body: `${clock}\n${await response.text()}` })
  })

test('switches to 3D and back, and works when there is no terrain', async ({ page }) => {
  await drawOnTime(page)
  const files: string[] = []
  page.on('request', (request) => files.push(request.url()))
  const requests = await openTrip(page)
  const place = await truckPlace(page)
  expect(files.filter((url) => library.test(url))).toHaveLength(0)

  const loaded = page.waitForResponse(library)
  await choose(page, '3D')
  await loaded
  await expect(note(page, 'Heights are drawn 5 times taller')).toBeVisible()
  await expect(page.locator('.truck')).toHaveCount(0)

  // The storm moves by itself.
  const before = await mapPicture(page)
  await expect
    .poll(async () => (await mapPicture(page)).equals(before), { timeout: 15_000 })
    .toBe(false)
  await slider(page).press('ArrowRight')
  await expect(page.getByText(/Truck at mile [1-9]/)).toBeVisible()
  await slider(page).press('ArrowLeft')

  await choose(page, '2D')
  await expect(page.locator('.truck')).toBeVisible()
  await expect(page.locator('.view-note')).toBeHidden()
  await isBackAt(page, place)
  expect(requests).toHaveLength(1)
})

test('keeps the weather still when the user wants less motion', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await openTrip(page)
  const flat = await steadyPicture(page)
  await choose(page, '3D')
  // A slow machine can pause while it still loads, so try again until the view is complete.
  await expect(async () => {
    const still = await steadyPicture(page)
    expect(still.equals(flat)).toBe(false)
    await page.waitForTimeout(500)
    expect((await mapPicture(page)).equals(still)).toBe(true)
  }).toPass({ timeout: 15_000 })
})

test('goes back to 2D when the 3D library cannot be loaded', async ({ page }) => {
  await page.route(library, (route) => route.abort())
  await openTrip(page)
  await choose(page, '3D').catch(() => undefined)
  await expect(note(page, '3D could not be shown')).toBeVisible()
  await expect(page.getByRole('radio', { name: '2D' })).toBeChecked()
  await expect(page.locator('.truck')).toBeVisible()
})

test('goes back to 2D when the browser takes the graphics away', async ({ page }) => {
  await openTrip(page)
  const place = await truckPlace(page)
  await choose(page, '3D')
  await page.waitForTimeout(1000)
  await page.locator('.map canvas').evaluate((canvas: HTMLCanvasElement) => {
    canvas.getContext('webgl2')?.getExtension('WEBGL_lose_context')?.loseContext()
  })
  await expect(note(page, '3D could not be shown')).toBeVisible()
  await expect(page.getByRole('radio', { name: '2D' })).toBeChecked()
  await expect(page.locator('.truck')).toBeVisible()
  await isBackAt(page, place)
})

test('goes back to 2D when frames stay slow', async ({ page }) => {
  await page.addInitScript(() => {
    const draw = window.requestAnimationFrame.bind(window)
    window.requestAnimationFrame = (callback) => window.setTimeout(() => draw(callback), 100)
  })
  await openTrip(page)
  await choose(page, '3D')
  await expect(note(page, '3D was too slow')).toBeVisible({ timeout: 15_000 })
  await expect(page.getByRole('radio', { name: '2D' })).toBeChecked()
  await expect(page.locator('.truck')).toBeVisible()
})
