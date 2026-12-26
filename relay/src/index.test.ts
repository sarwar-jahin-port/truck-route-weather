import assert from 'node:assert/strict'
import { beforeEach, mock, test } from 'node:test'

import relay from './index.ts'

const env = { RELAY_KEY: 'right' }
const FORECAST = 'https://relay.example/v1/forecast?latitude=39.3,41.8&longitude=-120.3,-87.6'

const upstream = mock.method(globalThis, 'fetch')
beforeEach(() => {
  upstream.mock.resetCalls()
  upstream.mock.mockImplementation(async () => Response.json({ ok: true }))
})

const ask = (url: string, init?: RequestInit, given: { RELAY_KEY?: string } = env) =>
  relay.fetch(new Request(url, init), given)

test('passes a forecast request on, without the key', async () => {
  const response = await ask(`${FORECAST}&apikey=right`)

  assert.equal(response.status, 200)
  assert.deepEqual(await response.json(), { ok: true })
  const sent = new URL(String(upstream.mock.calls[0]?.arguments[0]))
  assert.equal(sent.origin + sent.pathname, 'https://api.open-meteo.com/v1/forecast')
  assert.deepEqual(Object.fromEntries(sent.searchParams), {
    latitude: '39.3,41.8',
    longitude: '-120.3,-87.6',
  })
})

for (const [name, url, key] of [
  ['a wrong key', `${FORECAST}&apikey=wrong`, 'right'],
  ['no key', FORECAST, 'right'],
  ['an empty key when none is set', `${FORECAST}&apikey=`, ''],
  ['any key when none is set', `${FORECAST}&apikey=undefined`, undefined],
] as const) {
  test(`refuses ${name}`, async () => {
    const response = await ask(url, {}, key === undefined ? {} : { RELAY_KEY: key })
    assert.equal(response.status, 403)
    assert.equal(upstream.mock.callCount(), 0)
  })
}

for (const [name, url, method] of [
  ['another path', 'https://relay.example/v1/archive?apikey=right', 'GET'],
  ['another method', `${FORECAST}&apikey=right`, 'POST'],
] as const) {
  test(`does not pass on ${name}`, async () => {
    assert.equal((await ask(url, { method })).status, 404)
    assert.equal(upstream.mock.callCount(), 0)
  })
}

test('keeps the status and reset time of a refusal', async () => {
  upstream.mock.mockImplementation(
    async () => new Response('{}', { status: 429, headers: { 'X-RateLimit-Reset': '1798230653' } }),
  )
  const response = await ask(`${FORECAST}&apikey=right`)
  assert.equal(response.status, 429)
  assert.equal(response.headers.get('X-RateLimit-Reset'), '1798230653')
})

test('answers 502 when Open-Meteo cannot be reached', async () => {
  upstream.mock.mockImplementation(async () => {
    throw new TypeError('network failure')
  })
  assert.equal((await ask(`${FORECAST}&apikey=right`)).status, 502)
})
