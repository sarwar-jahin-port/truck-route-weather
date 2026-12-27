# Truck Route Weather

[![Checks](https://github.com/sarwar-jahin-port/truck-route-weather/actions/workflows/checks.yml/badge.svg?branch=main)](https://github.com/sarwar-jahin-port/truck-route-weather/actions/workflows/checks.yml)

**The safest route for a truck, using the weather at each point when the truck gets there, not the weather now.**

### [▶ Open the live app](https://truck-route-weather-live.onrender.com)

[API reference](https://truck-route-weather-api-live.onrender.com/api/docs) · [Architecture](docs/architecture.md) · [Decisions](docs/decisions.md) · [Development log](docs/DEVLOG.md)

*Free hosting sleeps when nobody uses it, so the first trip can take about a minute.*

![Three routes from Sacramento to Reno through a winter storm. The recommended one goes around the worst weather, and leaving three hours later is suggested.](docs/images/desktop.webp)

*A real forecast from 26 December 2026. The fastest route has twice as many High risk miles, so the app recommends a slower one, and says that leaving three hours later avoids them all.*

## At a glance

| | |
| --- | --- |
| **Problem** | A storm 700 miles away matters only if it is still there when the truck arrives |
| **Answer** | Three routes ranked by danger, the reasons, and a better time to leave |
| **Backend** | Python, Django REST Framework, with the safety rules in plain Python |
| **Frontend** | React, TypeScript, MapLibre, Three.js |
| **Quality** | 444 automated tests, strict types, and checks on every push |
| **Running** | Staging and production on Render, with a small Cloudflare Worker for weather requests |
| **Development time** | About 7 to 8 hours, over three days |

## Try it in a minute

1. Open the [live app](https://truck-route-weather-live.onrender.com) and enter **Sacramento, CA** to **Reno, NV**, with a load of 42,000 lb. In winter this road crosses mountain storms.
2. Read why the first route is recommended, then look at **When to leave**.
3. Drag the slider to move the weather and the truck through the trip.
4. Switch to **3D**.

## What it does

- **Three different routes** for a trip, mainly in the US, each through real places.
- **Weather on arrival**, every 10, 25 or 50 miles: wind, rain and snow for the hour the truck passes.
- **A clear answer with its reasons**, or "Do not travel" when no route is safe. Load weight counts in strong wind.
- **When to leave:** the same trip scored for each of the next 48 hours.
- **A weather map** with a 48-hour slider, in 2D or in 3D with real terrain, moving rain and snow, and the truck.
- **A phone layout** like a navigation app, with a full-screen map.

![The same storm in 3D, with terrain, rain, snow and the truck](docs/images/view-3d.webp)

![On a phone: the map with the answer below it, the best time to leave, and the 3D map in full screen](docs/images/phone.webp)

## How it works

```mermaid
flowchart LR
    F[React app] -->|one request| A[Django API]
    A --> S[Trip planning]
    S --> D[Safety rules<br/>plain Python]
    S --> P[Providers]
    P --> O[OSRM<br/>routes]
    P --> W[Open-Meteo<br/>weather]
    P --> G[Photon<br/>places]
```

1. OSRM gives the fastest routes. If fewer than three are really different, more are requested through cities beside the way.
2. Checkpoints are placed along each route, with the time the truck reaches them.
3. Open-Meteo gives the hourly forecast for each area the routes pass.
4. Fixed rules turn wind, rain, snow and load into a level from Low to No Travel. Routes are ranked by their most dangerous miles first, and driving time last.

- **The slider never calls the API.** One response holds all 49 hours, so moving it stays smooth.
- **The safety rules use neither Django nor the network.** They can be tested alone, on both sides of every limit. See [risk.py](backend/planner/domain/risk.py) and [its tests](backend/tests/domain/test_risk.py).
- **React never decides risk.** It only shows what the server decided.

The [architecture](docs/architecture.md) has the details, and the [exact rules](docs/backend.md) are written down.

## Decisions worth knowing

| Decision | Reason |
| --- | --- |
| [A route with any No Travel miles ranks last](docs/decisions.md#1-routes-with-no-travel-miles-always-rank-last) | Counting only Severe miles could recommend a road that is unsafe to drive |
| [Missing weather is Unknown, never Low](docs/decisions.md#5-missing-weather-is-unknown-never-low) | A gap in the forecast must not look safe |
| [Rain and snow use the hour that contains the arrival](docs/decisions.md#3-rain-and-snow-use-the-hour-that-contains-the-arrival) | The forecast labels them by the end of the hour, but wind by the moment |
| [Risk rules exist only on the server](docs/decisions.md#7-risk-rules-exist-only-on-the-server) | Two copies would drift apart |
| [No database](docs/decisions.md#11-no-application-database) | Nothing outlives a request except caches |
| [No sample results](docs/decisions.md#13-no-saved-or-sample-results) | If a service fails, the app says so |

[All decisions](docs/decisions.md)

## Measured

| | Target | Result |
| --- | --- | --- |
| New trip, Chicago - Wilmington, 752 miles | 6 s | 3.8 s on a laptop, 5.7 s on the free server |
| New trip, Miami - Seattle, 3,302 miles | 6 s | **7.0 s on a laptop, 15.4 s on the free server** |
| Script time for each slider step | 8 ms | 4.8 ms |
| Accessibility scan, WCAG 2.2 AA | No violations | No violations |

One run each, on 26 December 2026. The longest trips miss the target. [All measurements](docs/testing.md#measured-results), including what was not checked.

## Limits

- It does not know about traffic, accidents, storm closures, low bridges or truck restrictions. Mountain roads that close every winter are avoided by their usual dates.
- Driving times are those of a car, and rest stops are not included. Trips over 11 hours say so.
- The free weather service allows about three new long trips a minute. After that, the app asks for a moment.
- Tested in Chrome only. Safari, Firefox, real phones and screen readers are not yet tested.

## Next steps

1. A routing service for trucks, with heights, weights and restricted roads.
2. Rest stops, placed where the weather allows.
3. A server that does not sleep, with a shared cache.
4. Alerts when the forecast changes for a planned trip.

## How it was built

In about 7 to 8 hours of development over three days. The work was split into phases, each on its own branch, reviewed and tested on staging before release. The [development log](docs/DEVLOG.md) has the history, including what went wrong, and [CONTRIBUTING.md](CONTRIBUTING.md) the workflow.

## Run it locally

You need [uv](https://docs.astral.sh/uv/) and Node.js 24. uv installs Python 3.14 if it is missing. No accounts or keys are needed.

```bash
git clone https://github.com/sarwar-jahin-port/truck-route-weather.git
cd truck-route-weather
```

API, on port 8000:

```bash
cd backend
cp .env.example .env
export UV_ENV_FILE=.env
uv run python manage.py runserver
```

Frontend, in a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173.

<details>
<summary><b>Run the checks</b></summary>

In `backend`, with `UV_ENV_FILE=.env` set as above:

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy . && uv run pytest
```

In `frontend`, where the browser tests need Google Chrome:

```bash
npm run lint && npm run format:check && npm run typecheck && npm test && npm run build && npm run test:browser
```

In `relay`, the small Cloudflare Worker for [weather requests](docs/operations.md#set-up-the-weather-relay):

```bash
npm ci && npm run format:check && npm run typecheck && npm test
```

GitHub Actions runs the same checks on every push, and also builds and starts the API's Docker image.

</details>

## Author

Built by **Sarwar Jahin**, full-stack engineer. [GitHub profile](https://github.com/sarwar-jahin-port)
