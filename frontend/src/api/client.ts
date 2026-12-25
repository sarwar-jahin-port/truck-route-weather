const baseUrl = import.meta.env.VITE_API_BASE_URL ?? ''

export class ApiError extends Error {
  readonly status: number

  constructor(status: number) {
    super(`The API responded with status ${String(status)}.`)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function getJson(path: string, signal?: AbortSignal): Promise<unknown> {
  const response = await fetch(`${baseUrl}${path}`, { signal: signal ?? null })
  if (!response.ok) throw new ApiError(response.status)
  return response.json()
}
