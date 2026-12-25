# Operations

## Environments

| Environment | Branch | Purpose |
| --- | --- | --- |
| Local | Any | Development |
| Staging | `dev` | Check finished work together |
| Production | `main` | Live app |

Both apps run on Render, described in [render.yaml](../render.yaml): the API from its Dockerfile, and the frontend as static files. Render deploys `dev` after its automated checks pass. Production will be added with the first release.

Staging uses the free plan, so expect it to be slow. With a tenth of a processor, about what that plan has, a new trip took 28 s locally, and 63 s across the country. It also sleeps after 15 minutes without visitors and takes about a minute to wake. The project uses free services only. Before the first release, other free hosts will be compared: the best one does not sleep, has at least half a processor and calls out from its own address. See the [measurements](testing.md#measured-results). See [CONTRIBUTING.md](../CONTRIBUTING.md) for how changes move between branches.

## Configuration

| Variable | Used by | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | API | Required outside local development |
| `DJANGO_DEBUG` | API | Off by default |
| `DJANGO_ALLOWED_HOSTS` | API | Accepted host names |
| `CORS_ALLOWED_ORIGINS` | API | Allowed frontend addresses |
| `ROUTING_BASE_URL`, `WEATHER_BASE_URL`, `GEOCODING_BASE_URL`, `GEOCODING_FALLBACK_BASE_URL` | API | Provider addresses |
| `WEATHER_API_KEY` | API | Optional; for a paid weather plan, together with its `WEATHER_BASE_URL` |
| `VISITOR_ADDRESS_HEADER` | API | The header in which the hosting proxy puts the visitor's address, used for request limits. `CF-Connecting-IP` on Render. It must be one that visitors cannot set themselves |
| `VITE_API_BASE_URL` | Frontend | API address |

## Set up staging

1. In Render, choose New > Blueprint, connect this repository and select the `dev` branch.
2. Check that both services are free, then apply. The secret key is generated; nothing has to be entered.
3. If Render adds letters to an address because the name is taken, correct the addresses in `render.yaml`.
4. From `backend`, plan real trips with `uv run python -m scripts.check_live_plans https://truck-route-weather-api-staging.onrender.com`.

## Release

1. Automated checks pass on `dev`.
2. Plan a trip, move the slider and trigger one error on staging.
3. Merge `dev` into `main` and tag it.
4. Repeat step 2 on production.

To roll back, redeploy the previous tag.

## When something fails

| Symptom | Likely cause | Response |
| --- | --- | --- |
| "Weather data is busy" | Provider rate limit, often used up by other apps that share the host's address | Wait; it comes and goes. If frequent, move the API to a host with its own address |
| Place search finds cities but no street addresses | Photon is refusing the server, so the fallback answers | None; Photon is tried again every 10 minutes |
| Stale weather banner | Weather provider is down | None needed for up to 6 hours |
| 3D view has no terrain | Elevation tiles are unavailable | None; the 2D map is unaffected |
| No routes for any trip | Routing server is down | Point `ROUTING_BASE_URL` to another OSRM server |
| Frontend loads but every request fails | CORS or API address | Check `CORS_ALLOWED_ORIGINS` and `VITE_API_BASE_URL` |

Logs record request ID, provider, duration, result and cache use, but not trip locations. For the same reason, the access log leaves out the query of a place search.
