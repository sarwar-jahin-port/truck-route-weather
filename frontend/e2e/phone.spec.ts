import { devices, expect, test, type Page } from '@playwright/test'

import { openTrip } from './trip'

// Its size and touch screen. The browser stays Chrome.
const { viewport, isMobile, hasTouch } = devices['Pixel 7']
test.use({ viewport, isMobile, hasTouch })

const recommendation = (page: Page) => page.getByRole('heading', { name: 'Fastest route' }).first()
const scrolled = (page: Page) => page.locator('.panel').evaluate((panel) => panel.scrollTop)

test('the map fills the screen, with the answer already in view', async ({ page }) => {
  await openTrip(page)
  expect(await page.locator('.map').boundingBox()).toEqual({ x: 0, y: 0, ...viewport })
  await expect(recommendation(page)).toBeInViewport()
  await expect(page.getByText('Arrive Sat 1:36 PM')).toBeInViewport()

  await page.getByRole('button', { name: 'Full-screen map' }).tap()
  await expect(recommendation(page)).toBeHidden()
  await expect(page.getByRole('slider')).toBeInViewport()
  await page.getByRole('button', { name: 'Full-screen map' }).tap()
  await expect(recommendation(page)).toBeInViewport()
})

test('the sheet goes up for the details and down for the map', async ({ page }) => {
  await openTrip(page)
  await page.getByRole('button', { name: 'Show details' }).tap()
  await expect(page.getByRole('heading', { name: 'Routes, safest first' })).toBeInViewport()

  await page.getByRole('button', { name: /^Mile 110/ }).tap()
  await page.getByRole('button', { name: 'See on map' }).last().tap()
  await expect.poll(() => scrolled(page)).toBe(0)
  await expect(page.locator('.maplibregl-popup')).toContainText('Mile 110')

  // The map is free to be touched, and does not raise the sheet by itself.
  await page.getByRole('button', { name: /^Worst weather: severe risk from snow/ }).tap()
  await expect(page.locator('.maplibregl-popup')).toContainText('Severe')
  await expect.poll(() => scrolled(page)).toBe(0)
})

test('a trip is planned on a page of its own', async ({ page }) => {
  const requests = await openTrip(page)
  await page.getByRole('button', { name: /Where are you driving/ }).tap()
  const form = page.getByRole('dialog', { name: 'Plan your trip' })
  await expect(form).toBeVisible()
  await form.getByLabel('Load (lb)').fill('90000')
  await form.getByRole('button', { name: 'Find the safest route' }).tap()
  await expect(form.getByText('Enter whole pounds, from 0 to 80,000.')).toBeVisible()

  await form.getByLabel('Load (lb)').fill('30000')
  await form.getByRole('button', { name: 'Find the safest route' }).tap()
  await expect(form).toBeHidden()
  await expect(page.getByRole('button', { name: /Sacramento to Reno.*30,000 lb/ })).toBeVisible()
  await expect(recommendation(page)).toBeFocused()
  expect(await scrolled(page)).toBe(0)
  expect(requests).toHaveLength(2)
})
