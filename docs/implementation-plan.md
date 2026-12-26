# Implementation plan

The order of work, and what "finished" means for each phase. This is a working plan: when something learned during development changes it, update the phase and add a line to [Changes](#changes).

## Overview

| Phase | Result | Branch | Status |
| --- | --- | --- | --- |
| 0. Design | Agreed documents | `chore/design-docs` | Done |
| 1. Foundation | Empty backend and frontend that run and are checked automatically | `chore/foundation` | Done |
| 2. Routes | Three distinct routes with checkpoints and ETAs | `feature/route-planning` | Done |
| 3. Risk | Risk levels and route ranking | `feature/risk-engine` | Done |
| 4. Weather | Forecast for any checkpoint and hour | `feature/weather-data` | Done |
| 5. Trip API | One request returns a complete plan | `feature/trip-api` | Done |
| 6. Staging | Both apps running online | `chore/deployment` | Done |
| 7. Planner interface | Plan and compare routes on a map | `feature/planner-ui` | Done |
| 8. Heatmap | Weather along the corridor for 48 hours | `feature/weather-heatmap` | Done |
| 9. First release | All requirements live on `main` | Fixes go on each area's branch | Done |
| 10. 3D view | Terrain, moving weather and truck | `feature/3d-view` | Built; check on a real phone open |
| 11. Departure advisor | The best time to leave | `feature/departure-advisor` | Not started |
| 12. Final release | Complete README and measured results | `chore/design-docs` | Not started |

Phase 2 comes early because generating a third route is the least proven part of the design. Phase 6 comes before the interface so that hosting and rate-limit problems appear early.

## How each phase runs

1. Build the steps in order, with tests.
2. Run all checks and add a [development log](DEVLOG.md) entry.
3. Review. Changes are made on the same branch.
4. Commit and merge into `dev`.
5. Update the status above, and any design document that no longer matches.

A phase starts only when the previous one is merged and the next is agreed.

## Phase 1: Foundation

1. Django project with settings read from the environment, and `/api/health`.
2. React and TypeScript project that shows the API's status.
3. Formatting, linting, type checks and one real test on each side.
4. Dockerfile for the API.
5. GitHub Actions running every check on each push.

**Finished when:** both apps start using the documented commands, and all checks pass locally and on GitHub.

## Phase 2: Routes

1. Domain types for places, routes and checkpoints.
2. OSRM client, tested with recorded responses.
3. Route comparison: overlap, doubling back and time limits.
4. Extra routes through nearby cities, with the fallbacks in [backend.md](backend.md#three-routes).
5. Checkpoints and ETAs.
6. A script, run by hand, that tries 10 varied city pairs on the live service.

**Finished when:** all 10 pairs give three distinct routes, and checkpoint lengths add up to each route's distance.

**If it fails:** compare other ways of generating routes, record the result in [research.md](research.md), and revise this phase before continuing.

## Phase 3: Risk

1. Thresholds and load limits in one place.
2. Risk level for a checkpoint, including Unknown and the cause.
3. Route summary: miles by level and average risk.
4. Ranking and the reasons shown to the driver.

**Finished when:** every case listed in [testing.md](testing.md#cases-that-must-exist) for thresholds, load and ranking passes.

## Phase 4: Weather

1. Open-Meteo client that checks the units it receives.
2. Correct hour selection for rain, snow and wind. Round `rain + showers`, so that a sum such as 0.01 + 0.09 is exactly 0.10.
3. Shared grid cells and caching.
4. Behaviour for gaps, timeouts and rate limits.

**Finished when:** recorded-response tests cover each failure, and one live long trip stays within the free limit.

## Phase 5: Trip API

1. Place search with time zones.
2. Trip planning service joining phases 2 to 4.
3. Input validation, error codes and request throttling.
4. Route caching, and a way to bring slow route searches within the target time.
5. Heatmap frames and legend in the response.
6. API reference generated from the code.

**Finished when:** a real trip returns the full documented response within the [target time](product.md#quality-goals), and each error code has a test.

## Phase 6: Staging

1. Deploy the API and frontend from `dev`.
2. Set secrets, allowed hosts and CORS.
3. Plan several live trips from the server to check rate limits.

**Finished when:** a trip can be planned against the online API. The shared host turned out to be rate-limited at times. This is accepted for staging, and free hosts are compared in phase 9.

## Phase 7: Planner interface

Planned as two reviews, delivered as one because the parts were easier to judge together.

**Part A**
1. Visual style: colours, type, spacing and the risk scale.
2. Trip form with place search and validation.
3. Map with three routes and checkpoints.

**Part B**
1. Recommendation and route cards.
2. Checkpoint details and list.
3. Loading, error, stale and No Travel states.
4. Phone layout and keyboard use.

**Finished when:** requirements R1 to R6 in [product.md](product.md#requirements) work on staging, on desktop and phone.

## Phase 8: Heatmap

1. Interpolated canvas with the corridor fade.
2. Slider with date, time, play and keyboard control.
3. Overall, wind, rain and snow layers.
4. Browser test that moving the slider makes no API requests.
5. Performance measurement.

**Finished when:** R7 works and the slider meets its target. If it does not, profile first, then consider moving the drawing to the GPU.

## Phase 9: First release

1. Compare free hosts for the API, and move it if one has its own address or more speed.
2. Check R1 to R7 on staging, one by one.
3. Test with each provider unavailable.
4. Accessibility check.
5. Update the README with the live link.
6. Merge `dev` into `main`, tag `v1.0.0`, [set up production](operations.md#set-up-production) and check it.

**Finished when:** every requirement works in production.

## Phase 10: 3D view

1. Terrain and camera.
2. Truck following the slider.
3. Rain, snow and wind from the forecast.
4. Switch between 2D and 3D, with automatic fallback.
5. Performance measurement on a phone.

**Finished when:** it runs smoothly on a mid-range phone or returns to 2D, and the time to the first result has not increased.

## Phase 11: Departure advisor

1. Score the routes for each departure hour, using the existing risk rules.
2. Add the results to the API.
3. Show the options and the first safe departure.

**Finished when:** each suggested departure gives the same result as planning that trip directly.

## Phase 12: Final release

1. Record measured performance in [testing.md](testing.md).
2. Complete the README: screenshots, live link, decisions, limits and next steps.
3. Follow the setup instructions on a clean machine.
4. Merge `dev` into `main`, tag `v1.1.0` and check production.

**Finished when:** someone new can run the project using only the README.

## If time is short

Drop phase 11 first, then phase 10. Phases 1 to 9 and 12 are never dropped.

## Changes

| Date | Change | Reason |
| --- | --- | --- |
| 2026-12-25 | First version | |
| 2026-12-25 | Phase 5 also covers route search time | Some searches take up to 8 s; the target for a whole plan is 6 s |
