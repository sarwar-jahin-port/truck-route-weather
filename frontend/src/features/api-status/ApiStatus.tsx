import { useQuery } from '@tanstack/react-query'

import { getJson } from '../../api/client'

export function ApiStatus() {
  const { status, refetch } = useQuery({
    queryKey: ['health'],
    queryFn: ({ signal }) => getJson('/api/health', signal),
    retry: 1,
  })

  if (status === 'pending') return <p role="status">Connecting to the API…</p>
  if (status === 'success') return <p role="status">API connected</p>
  return (
    <div role="alert">
      <p>The API is not responding.</p>
      <button type="button" onClick={() => void refetch()}>
        Try again
      </button>
    </div>
  )
}
