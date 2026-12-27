import { expect, test } from '@playwright/test'

import { openTrip, slider } from './trip'

const TARGET_MS = 8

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
