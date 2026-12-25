# Operations

## Environments

| Environment | Branch | Purpose |
| --- | --- | --- |
| Local | Any | Development |
| Staging | `dev` | Check finished work together |
| Production | `main` | Live app |

The frontend is planned for Vercel and the API for Render. The API is built from one Dockerfile, so every environment runs the same thing. Production needs an instance that does not sleep. See [CONTRIBUTING.md](../CONTRIBUTING.md) for how changes move between branches.

## Configuration

| Variable | Used by | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | API | Required outside local development |
| `DJANGO_DEBUG` | API | Off by default |
| `DJANGO_ALLOWED_HOSTS` | API | Accepted host names |
| `CORS_ALLOWED_ORIGINS` | API | Allowed frontend addresses |
| `ROUTING_BASE_URL`, `WEATHER_BASE_URL`, `GEOCODING_BASE_URL` | API | Provider addresses |
| `WEATHER_API_KEY` | API | Optional; for a paid weather plan, together with its `WEATHER_BASE_URL` |
| `PROXY_COUNT` | API | How many proxies stand before the API. If wrong, all visitors share one request limit |
| `VITE_API_BASE_URL` | Frontend | API address |

## Release

1. Automated checks pass on `dev`.
2. Plan a trip, move the slider and trigger one error on staging.
3. Merge `dev` into `main` and tag it.
4. Repeat step 2 on production.

To roll back, redeploy the previous tag.

## When something fails

| Symptom | Likely cause | Response |
| --- | --- | --- |
| "Weather data is busy" | Provider rate limit, possibly shared with other apps on the host | Wait a minute; if frequent, set `WEATHER_API_KEY` |
| Stale weather banner | Weather provider is down | None needed for up to 6 hours |
| 3D view has no terrain | Elevation tiles are unavailable | None; the 2D map is unaffected |
| No routes for any trip | Routing server is down | Point `ROUTING_BASE_URL` to another OSRM server |
| Frontend loads but every request fails | CORS or API address | Check `CORS_ALLOWED_ORIGINS` and `VITE_API_BASE_URL` |

Logs record request ID, provider, duration, result and cache use, but not trip locations. For the same reason, the access log leaves out the query of a place search.
