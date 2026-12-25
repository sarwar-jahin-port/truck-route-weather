import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'

import { ApiStatus } from './ApiStatus'

function renderStatus() {
  const client = new QueryClient({ defaultOptions: { queries: { retryDelay: 0 } } })
  render(
    <QueryClientProvider client={client}>
      <ApiStatus />
    </QueryClientProvider>,
  )
}

afterEach(cleanup)

test('shows that the API is connected', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(Response.json({ status: 'ok' })))

  renderStatus()

  expect(await screen.findByText('API connected')).toBeTruthy()
})

test('explains a failure and recovers when retried', async () => {
  const fetchMock = vi
    .fn()
    .mockImplementation(() => Promise.resolve(new Response('', { status: 503 })))
  vi.stubGlobal('fetch', fetchMock)

  renderStatus()
  const retry = await screen.findByRole('button', { name: 'Try again' })
  fetchMock.mockResolvedValue(Response.json({ status: 'ok' }))
  fireEvent.click(retry)

  expect(await screen.findByText('API connected')).toBeTruthy()
})
