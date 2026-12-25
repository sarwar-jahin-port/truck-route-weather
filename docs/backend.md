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

A checkpoint takes the highest of its wind, rain, snow and load levels, and records which one caused it. Rain is `rain + showers`. If any value is missing, the known values can still prove No Travel; otherwise the level is **Unknown**.

Values are not rounded before classification: 34.6 mph is Moderate.

## Three routes

1. Ask OSRM for alternatives.
2. If fewer than three are distinct, request routes through cities beside the corridor, from a small bundled list.
3. Reject a candidate that takes over 1.5x the fastest time, shares over 70% of an accepted route, or doubles back.
4. If there are still fewer than three, relax those limits in a fixed order and label the result "Long detour".
5. As a last resort, use points offset from the direct line.

If three distinct routes cannot be found, the API returns an error instead of presenting near-copies as choices.

## Checkpoints and ETAs

- Placed at the origin, every 10, 25 or 50 miles, and at the destination.
- ETA is the departure time plus the time of each road segment up to that point, so slow stretches are reflected.
- Each checkpoint represents the road from halfway to the previous one to halfway to the next. These lengths always add up to the route distance.

## Weather at a checkpoint

| Value | Hour used | Arrival at 14:20 |
| --- | --- | --- |
| Rain, showers, snow | The hour containing the arrival, which is labelled by its end | 15:00 |
| Wind speed, direction and gusts | Nearest hour; a half-hour tie uses the later one | 14:00 |

An arrival exactly on the hour uses that hour's value. Scoring uses sustained wind. Gusts are shown for information, and direction only drives the wind animation.

Points are grouped into grid cells of about 0.1 degrees, so overlapping routes share data. Above 400 cells the grid becomes coarser, and the response reports the size used.

## Ranking

Routes fall into three groups, best first: complete forecast, some Unknown miles, any No Travel miles. Within a group:

1. Fewest No Travel miles
2. Fewest Severe miles
3. Fewest High miles
4. Lowest average risk, weighted by distance and excluding Unknown miles
5. Shortest travel time

Miles are compared to 0.1 and average risk to 0.01, so rounding noise cannot decide the result. If every route has No Travel miles, none is recommended.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Service status |
| GET | `/api/places?q=` | Place search, including each place's time zone |
| POST | `/api/trips/plan` | Plan a trip |
| GET | `/api/docs` | Interactive API reference |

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

`departure_local` is in the origin's time zone. Departure may be from now to 7 days ahead, load from 0 to 80,000 lb.

Response, by section:

| Field | Contents |
| --- | --- |
| `routes[]` | Name, rank, distance, duration, arrival, geometry, miles by level, average risk, checkpoints |
| `routes[].checkpoints[]` | Mile, position, ETA, time zone, weather, level, cause, whether a load rule applied |
| `recommendation` | Route ID, or null if none is safe, and the reasons |
| `heatmap` | Grid cells, and wind, wind direction, rain, snow and risk level for 49 hours from departure |
| `legend` | Thresholds for colours, so the frontend does not define them |
| `weather` | Live or stale; time fetched; grid size |

The heatmap uses the same hour selection and risk code as the checkpoints, so the two always agree.

## Errors

```json
{"code": "weather_rate_limited", "message": "Weather data is busy. Try again in a minute.", "retryable": true, "request_id": "8f3c1a"}
```

| Code | Status |
| --- | --- |
| `invalid_input` (also lists fields) | 400 |
| `no_route`, `not_enough_routes` | 422 |
| `too_many_requests` | 429 |
| `routing_unavailable`, `weather_unavailable`, `weather_rate_limited` | 503 |

## Caching

| Data | Kept for |
| --- | --- |
| Places and routes | 24 hours |
| Weather by grid cell | 1 hour; usable for up to 6 hours if the provider fails, and marked stale |

## Calling providers

- Every call has a timeout. Temporary failures are retried once.
- Independent calls run at the same time, within each provider's limits.
- After a 429, weather calls pause until the limit resets. Cached data is used meanwhile.
- Each request has an ID that appears in its logs and error response.
