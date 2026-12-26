# Architecture

## Overview

```mermaid
flowchart LR
    U[Driver] --> F[React app]
    F -->|JSON| A[Django API]
    A --> S[Trip planning service]
    S --> D[Domain rules]
    S --> P[Providers]
    P --> C[(Cache)]
    P --> O[OSRM]
    P --> W[Open-Meteo]
    P --> G[Photon]
    F --> M[Map and terrain tiles]
```

| Part | Responsibility | Must not |
| --- | --- | --- |
| React app | Input, map, slider, explanations | Decide risk or rank routes |
| API layer | Validate input, format output, map errors | Contain business rules |
| Planning service | Run the steps in order | Know provider formats |
| Domain | Risk, checkpoints, ranking | Import Django or use the network |
| Providers | Call outside services, convert units, cache | Make safety decisions |

Dependencies point inward: everything may use the domain, and the domain uses nothing else. The safety rules can therefore be tested in isolation, and a provider replaced without touching them.

## Planning a trip

```mermaid
sequenceDiagram
    participant F as React app
    participant A as Django API
    participant R as OSRM
    participant W as Open-Meteo
    F->>A: POST /api/trips/plan
    A->>R: Request alternatives
    A->>R: Request several routes via cities at once, if fewer than 3
    A->>A: Place checkpoints and calculate ETAs
    A->>W: Request forecast for unique grid cells
    A->>A: Score, rank and build heatmap frames
    A-->>F: Routes, recommendation and 49 frames
    Note over F: The slider uses loaded frames only
```

## Repository layout

```
backend/
  config/       settings and URLs
  planner/
    domain/     thresholds, risk, checkpoints, ranking, departures
    providers/  routing, weather, geocoding
    services/   trip planning
    api/        serializers, views, errors
  tests/
frontend/
  src/
    api/        client and generated types
    features/   trip-form, route-comparison, departures, trip-map, forecast-slider,
                view-3d, phone
relay/          Cloudflare Worker that passes weather requests on
docs/
```

## Data

There is no application database, because nothing belongs to a user or outlives a request. Provider responses are cached in process memory. The API runs as one process with several threads, so they share that cache. More than one process would need a shared cache such as Redis; Django's cache settings allow that without changing planning code.

## Security

- Only the API's configured provider addresses are called; users cannot supply URLs.
- Input is validated and size-limited, and requests are throttled by IP.
- Secrets come from environment variables. CORS allows only the known frontend.
- Trip locations are not written to application logs.
