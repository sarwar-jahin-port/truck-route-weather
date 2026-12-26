import { expect, test } from '@playwright/test'

import { HOURS, mapPicture, openTrip, slider } from './trip'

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
