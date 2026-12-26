/**
 * Passes the API's forecast requests on to Open-Meteo.
 *
 * Open-Meteo limits free use by address, and a free host shares its address with other apps. It
 * counts Cloudflare Workers by their owner instead: https://open-meteo.com/en/terms
 */

const FORECAST_PATH = '/v1/forecast'
const OPEN_METEO = 'https://api.open-meteo.com'

interface Env {
  /** Set with `wrangler secret put RELAY_KEY`, and in the API as WEATHER_API_KEY. */
  RELAY_KEY?: string
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const { pathname, searchParams } = new URL(request.url)
    // Without a key this would be open to anyone, so a missing one refuses everything.
    if (!env.RELAY_KEY || searchParams.get('apikey') !== env.RELAY_KEY)
      return new Response('Wrong or missing key.', { status: 403 })
    if (request.method !== 'GET' || pathname !== FORECAST_PATH)
      return new Response('Only forecasts can be requested.', { status: 404 })

    searchParams.delete('apikey')
    try {
      // The answer goes back as it is, because the API reads the limit from its status and headers.
      return await fetch(`${OPEN_METEO}${FORECAST_PATH}?${searchParams}`, {
        headers: { 'User-Agent': request.headers.get('User-Agent') ?? 'truck-route-weather' },
      })
    } catch {
      return new Response('Open-Meteo did not answer.', { status: 502 })
    }
  },
}
