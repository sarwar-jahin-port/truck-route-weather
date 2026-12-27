# Operations

## Environments

| Environment | Branch | Purpose |
| --- | --- | --- |
| Local | Any | Development |
| [Staging](https://truck-route-weather-staging.onrender.com) | `dev` | Check finished work together |
| [Production](https://truck-route-weather-live.onrender.com) | `main` | Live app |

Both apps run on Render: the API from its Dockerfile, and the frontend as static files. Staging is described in [render.yaml](../render.yaml) and production in [render.production.yaml](../render.production.yaml). Render deploys each branch after its automated checks pass.

Both use the free plan, so expect them to be slow. With a tenth of a processor, about what that plan has, a new trip took 28 s locally, and 63 s across the country. They also sleep after 15 minutes without visitors and take about a minute to wake. Together they may run 750 hours a month, and they share the relay's weather limits. The project uses free services only. Other free hosts were [compared](research.md#hosting) before the first release. See the [measurements](testing.md#measured-results). See [CONTRIBUTING.md](../CONTRIBUTING.md) for how changes move between branches.

## Configuration

| Variable | Used by | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | API | Required outside local development |
| `DJANGO_DEBUG` | API | Off by default |
| `DJANGO_ALLOWED_HOSTS` | API | Accepted host names |
| `CORS_ALLOWED_ORIGINS` | API | Allowed frontend addresses |
| `ROUTING_BASE_URL`, `WEATHER_BASE_URL`, `GEOCODING_BASE_URL`, `GEOCODING_FALLBACK_BASE_URL` | API | Provider addresses |
| `WEATHER_API_KEY` | API | The weather relay's key, together with its address in `WEATHER_BASE_URL` |
| `RELAY_KEY` | Relay | The same key, stored as a Cloudflare secret |
| `VISITOR_ADDRESS_HEADER` | API | The header in which the hosting proxy puts the visitor's address, used for request limits. `CF-Connecting-IP` on Render. It must be one that visitors cannot set themselves |
| `VITE_API_BASE_URL` | Frontend | API address |

## Set up staging

1. In Render, choose New > Blueprint, connect this repository and select the `dev` branch.
2. Check that both services are free, then apply. The secret key is generated; nothing has to be entered.
3. If Render adds letters to an address because the name is taken, correct the addresses in `render.yaml`.
4. From `backend`, plan real trips with `uv run python -m scripts.check_live_plans https://truck-route-weather-api-staging.onrender.com`.

## Set up production

Do this once, after the first merge into `main`.

1. In Render, choose New > Blueprint, connect this repository, select the `main` branch and enter `render.production.yaml` as the Blueprint Path.
2. Render asks for `WEATHER_BASE_URL` and `WEATHER_API_KEY`. Enter the same values as on staging.
3. Check that both services are free and that their names have no added letters, then deploy.
4. Plan real trips with the script above, using `https://truck-route-weather-api-live.onrender.com`.

## Set up the weather relay

Open-Meteo limits free use by address, and Render shares its addresses with other customers. The relay in `relay` is a small Cloudflare Worker that passes forecast requests on, because Open-Meteo counts Workers by their owner. It needs a free Cloudflare account.

1. In `relay`, run `npm ci`, then `npx wrangler login` and sign in.
2. Run `npm run deploy`. The first time it asks for a name for your `workers.dev` address. Note the address it prints.
3. Create a long random key, for example with `openssl rand -hex 32`.
4. Run `npx wrangler secret put RELAY_KEY` and paste the key. Until then the relay refuses everything.
5. In Render, open the API's Environment page. Set `WEATHER_BASE_URL` to the relay's address and `WEATHER_API_KEY` to the key, then save.
6. Plan real trips with the script in step 4 above.

To go back, remove both variables in Render. The relay keeps no logs, because they would contain trip locations.

To try it locally, put `RELAY_KEY=anything` in `relay/.dev.vars`, run `npm run dev` there, and start the API with `WEATHER_BASE_URL=http://127.0.0.1:8787` and the same key.

## Release

1. Automated checks pass on `dev`.
2. Plan a trip, move the slider and trigger one error on staging.
3. Merge `dev` into `main` and tag it. Render deploys it after the checks pass.
4. Repeat step 2 on production.

To roll back, redeploy the previous tag.

## When something fails

| Symptom | Likely cause | Response |
| --- | --- | --- |
| "Weather data is busy" | Provider rate limit, often used up by other apps that share the host's address | Wait; it comes and goes. Check that the API uses the [weather relay](#set-up-the-weather-relay) |
| "The weather service is not answering" on every new trip | The relay refuses the API | Check that `WEATHER_API_KEY` and `RELAY_KEY` are the same |
| Place search finds cities but no street addresses | Photon is refusing the server, so the fallback answers | None; Photon is tried again every 10 minutes |
| Stale weather banner | Weather provider is down | None needed for up to 6 hours |
| 3D view has no terrain | Elevation tiles are unavailable | None; the 3D view stays flat, and the 2D map is unaffected |
| No routes for any trip | Routing server is down | Point `ROUTING_BASE_URL` to another OSRM server |
| Frontend loads but every request fails | CORS or API address | Check `CORS_ALLOWED_ORIGINS` and `VITE_API_BASE_URL` |

Logs record request ID, provider, duration, result and cache use, but not trip locations. For the same reason, the access log leaves out the query of a place search.
