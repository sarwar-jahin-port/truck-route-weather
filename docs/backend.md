# Backend

Python, Django and Django REST Framework. See [architecture.md](architecture.md) for how the parts fit together.

## Risk rules

| Level | Score | Wind (mph) | Rain (in/hr) | Snow (in/hr) |
| --- | --- | --- | --- | --- |
| Low | 0 | < 25 | < 0.10 | < 0.5 |
| Moderate | 1 | 25 to < 35 | 0.10 to < 0.25 | 0.5 to < 1.0 |
| High | 2 | 35 to < 45 | 0.25 to < 0.50 | 1.0 to < 2.0 |
| Severe | 3 | 45 to < 55 | 0.50 to 1.00 | 2.0 to 3.0 |
| No Travel | 4 | >= 55 | > 1.00 | > 3.0 |

Load rules raise the level further:

| Wind (mph) | Load | Level |
| --- | --- | --- |
| >= 55 | Any | No Travel |
| 45 to < 55 | > 30,000 lb | No Travel |
| 35 to < 45 | > 40,000 lb | Severe |

A checkpoint takes the highest of its wind, rain, snow and load levels, and records what caused it. If several share the highest level, all are recorded. The load is a cause only when it raises the level above the wind's own. Rain is `rain + showers`. If any value is missing, the known values can still prove No Travel; otherwise the level is **Unknown**.

Values are not rounded before classification: 34.6 mph is Moderate. Negative or unreadable values are refused, because they could otherwise pass as Low.

## Three routes

1. Ask OSRM for alternatives. At the same time, ask its table service for the driving time through up to 90 cities beside the corridor, and four points beside its middle. That is one request for all of them.
2. Drop alternatives that break a rule in [Routes that are ruled out](#routes-that-are-ruled-out). Accept the fastest one left, then any other that is distinct.
3. If routes are missing, pick the cities that best balance little extra time against distance from the accepted routes and from each other. Request one more route than is missing, up to 3.
4. If still missing, do the same once more, now also using the four points. This mostly helps short trips.
5. If still missing, relax the limits, reconsider the rejected routes and try once more.

Several routes come from one request, because OSRM's public server allows one request a second. The request describes one long drive (origin, city, destination, origin, next city, destination), which is then cut into separate routes. A search needs 2 to 5 requests.

| Limit | Standard | Relaxed |
| --- | --- | --- |
| Time compared with the fastest route | 1.5x | 2x |
| Road shared with an accepted route | 70% | 80% |
| Miles driven twice on the same road | 5 | 5 |

Shared road is measured both ways and the larger share counts, because a long route can contain nearly all of a shorter one. Routes over 1.5x the fastest time are labelled "Long detour".

If three distinct routes cannot be found, the API returns an error instead of presenting near-copies as choices. Trips under 5 miles are refused, as are places more than 5 miles from any road, because OSRM would silently move them.

Routes are named after the city they were sent through, or the largest city that only they pass. City data comes from Natural Earth (public domain) and covers the world. Only cities in the countries where the trip starts or ends are used.

### Routes that are ruled out

OSRM does not consider either of these, so every route is checked, and the search replaces any that fails.

- **Leaving the country without need.** This applies when both ends are on the same unbroken land, so a trip to Alaska may still cross Canada. A route fails if it spends more than 3 miles at least 2.5 miles inside another country. The margin is there because the outlines are up to 2 miles off, and some highways run right beside a border.
- **Roads closed for the winter.** A bundled list has 33 US mountain roads that close every year. A route fails if it uses one between its usual closing and opening dates, on any day of the trip. The list is not live: it does not know about storm closures or an early opening.

## Checkpoints and ETAs

- Placed at the origin, every 10, 25 or 50 miles, and at the destination.
- ETA is the departure time plus the time of each road segment up to that point, so slow stretches are reflected. OSRM's segment times leave out delays at turns, up to about 2% in tests, so they are scaled to match its total.
- A checkpoint within a mile of the destination is dropped, because it would only repeat it.
- Each checkpoint represents the road from halfway to the previous one to halfway to the next. These lengths always add up to the route distance.

## Weather at a checkpoint

| Value | Hour used | Arrival at 14:20 |
| --- | --- | --- |
| Rain, showers, snow | The hour containing the arrival, which is labelled by its end | 15:00 |
| Wind speed, direction and gusts | Nearest hour; a half-hour tie uses the later one | 14:00 |

An arrival exactly on the hour uses that hour's value. Scoring uses sustained wind. Gusts are shown for information, and direction only drives the wind animation.

Points are grouped into grid cells of about 0.1 degrees, so overlapping routes share data. Above 350 cells the grid becomes coarser, and the response reports the size used. In practice this affects only very long trips with close checkpoints: Los Angeles - New York every 10 miles uses cells of 0.4 degrees, about 28 miles.

Each forecast covers 14 days: a departure up to 7 days ahead, plus up to 7 days of driving. A value that is missing or impossible becomes a gap, which leads to Unknown. A changed unit, or hours out of order, is an error.

## Ranking

Routes fall into three groups, best first: complete forecast, some Unknown miles, any No Travel miles. Within a group:

1. Fewest No Travel miles
2. Fewest Severe miles, counting Unknown miles as Severe
3. Fewest High miles
4. Lowest average risk, weighted by distance and excluding Unknown miles
5. Shortest travel time

Miles are compared to 0.1 and average risk to 0.01, so rounding noise cannot decide the result. If every route has No Travel miles, or no route has any forecast, none is recommended.

The driver sees the first difference that decided against each other route, for example "High miles: 0, against 50 on Via Dayton, Ohio", and how much longer the choice takes than the fastest route.

## Departure advisor

Every plan also scores the chosen departure and each of the next 48 hours, up to the 7 days that can be planned. Routes stay the same and arrivals move by whole hours, so this needs no further requests.

- For each hour, the routes are ranked with the rules above and the best one is kept.
- **First without Severe:** the first departure whose best route has no Severe, No Travel or Unknown miles.
- **Lowest risk:** the departure that is best by forecast group, then No Travel, Severe and High miles. Average risk and time are left out, because a tiny difference is not worth waiting for. The earliest wins a tie.
- Winter closures can change the routes from one day to the next. Hours on a day with different closures near the trip are left out, because planning them could give other routes.
- When clocks go back, the second of two equal hours is left out, because it cannot be entered.

Each departure gives the same result as planning the trip for that time. A test compares all 49, and `scripts.check_live_plans` compares some of them on real trips.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Service status |
| GET | `/api/places?q=` | Place search, including each place's time zone |
| POST | `/api/trips/plan` | Plan a trip |
| GET | `/api/docs` | Interactive API reference, generated from the code |
| GET | `/api/schema` | The same reference as an OpenAPI file |

Request:

```json
{
  "origin": {"name": "Denver, CO", "lat": 39.74, "lon": -104.99},
  "destination": {"name": "Chicago, IL", "lat": 41.88, "lon": -87.63},
  "departure_local": "2026-12-27T06:00",
  "load_weight_lb": 42000,
  "checkpoint_interval_miles": 25
}
```

`departure_local` is in the origin's time zone. Departure may be from now to 7 days ahead, load from 0 to 80,000 lb. A time up to 10 minutes ago still counts as now. When clocks go forward, a skipped time is refused; when they go back, a repeated time means the first one. The interval is optional and defaults to 25.

The reference describes every field. A test compares it with real answers, so the two cannot drift apart.

Response, by section:

| Field | Contents |
| --- | --- |
| `origin`, `destination` | Name, position, time zone |
| `routes[]` | Best first: ID, rank, name, distance, duration, arrival, line, miles by level, average risk, checkpoints |
| `routes[].checkpoints[]` | Mile, position, ETA in UTC and local time, time zone, weather, level, causes, whether the load raised the level |
| `recommendation` | Route ID, or null if none is safe, and the reasons |
| `departures` | For each hour: departure, arrival, best route, worst level, miles by level. Also the positions of the first without Severe and of the lowest risk |
| `heatmap` | Grid cells, and wind, wind direction, rain, snow and risk level for 49 hours from departure |
| `legend` | Thresholds for colours, so the frontend does not define them |
| `weather` | Live or stale; time fetched; grid size |

Lines are simplified to within about 60 feet and answers are compressed: Chicago - Wilmington is 58 KB.

The heatmap covers the cells under the routes and one more on each side. Cells are 0.5 degrees, or larger on long trips, to keep them under 200. It uses the same hour selection and risk code as the checkpoints, but larger cells, so a checkpoint can differ slightly from the colour under it. The checkpoint is the more exact one.

## Errors

```json
{"code": "weather_rate_limited", "message": "Weather data is busy. Try again in a minute.", "retryable": true, "request_id": "91a502ff44e7"}
```

| Code | Status |
| --- | --- |
| `invalid_input` (also lists fields) | 400 |
| `no_route`, `not_enough_routes` | 422 |
| `too_many_requests` | 429 |
| `routing_unavailable`, `weather_unavailable`, `weather_rate_limited`, `places_unavailable` | 503 |
| `not_found`, `method_not_allowed`, `internal_error` | 404, 405, 500 |

When the time to wait is known, it is in the `Retry-After` header. Each visitor may plan 20 trips and search 60 places a minute.

## Caching

| Data | Kept for |
| --- | --- |
| Places | 24 hours, up to 2,000 searches |
| Routes, by origin, destination and the winter closures near the trip | 24 hours, up to 500,000 points: about 5 trips across the country, or 25 of 700 miles |
| Weather by grid cell | 1 hour; usable for up to 6 hours if the provider fails, and marked stale. At most 2,000 cells, oldest dropped first |

If only part of a weather fetch fails, the part that arrived is kept, so a retry asks only for the rest. The same trip planned twice at the same moment is fetched once. Route searches run one at a time, because the one request a second is shared by everyone.

## Calling providers

- Every call has a timeout. Temporary failures are retried once.
- Independent calls run at the same time, within each provider's limits. OSRM's public server allows one request a second.
- Place search asks Photon first. If that fails, Open-Meteo answers and Photon is left alone for 10 minutes. Open-Meteo knows cities, towns and postcodes, but no street addresses.
- Weather is fetched 100 cells at a time, with up to 4 calls at once. The service refuses more than about 5 at once, even below its limit of 600 places a minute.
- After a 429, weather calls pause until the reset time the provider gives, but for no more than 5 minutes, or for a minute if it gives none. The error message says how long to wait. Cached data is used meanwhile.
- Each request has an ID that appears in its logs and error response.
