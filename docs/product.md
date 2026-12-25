# Product

## Problem

A truck driver choosing a route usually sees distance and time. Weather apps show conditions *now*, or for one city. Neither tells the driver what the weather will be at mile 400 when the truck gets there, or whether the load makes it unsafe.

## Users

- **Driver (primary):** plans a long trip, often on a phone. Needs a clear answer and the reason for it.
- **Dispatcher (secondary):** compares options on a desktop and may delay a departure.

## Goal

Recommend the safest reasonable route using the weather expected at each point on arrival, the load weight and the travel time.

## Requirements

| ID | Requirement | Accepted when |
| --- | --- | --- |
| R1 | Enter origin, destination, departure date/time and load weight | Invalid input is explained next to the field |
| R2 | Offer 3 route options | 3 distinct routes are returned for each supported trip |
| R3 | Sample weather every 10, 25 or 50 miles at the truck's arrival time | Every checkpoint shows its own ETA and the forecast for that time |
| R4 | Score risk using the weather and load rules | Every threshold and load limit has a boundary test |
| R5 | Recommend the best route | Ranking follows the documented order and the reason is shown |
| R6 | Show routes, checkpoints, risk, ETAs and summaries on a map | All are visible without leaving the page |
| R7 | Show a weather heatmap along the corridor with a 0-48 hour slider | Moving the slider makes no network requests |

The exact rules are in [backend.md](backend.md).

## Planned addition

**Departure advisor.** Scores the same routes for each departure in the next 48 hours, for example "Leave 5 hours later: Severe miles drop from 84 to 0." It starts only after R1-R7 work together on staging.

## Quality goals

| Area | Target |
| --- | --- |
| New plan | Under 6 s |
| Repeated plan (cached) | Under 300 ms on the server |
| Slider | Under 8 ms of scripting per frame |
| Accessibility | WCAG 2.2 AA; risk never shown by colour alone |

These are targets. Measured results will be recorded in [testing.md](testing.md).

## Out of scope

- Accounts and saved trips
- Live traffic, road closures and turn-by-turn navigation
- Low bridges, truck restrictions and hazmat routing
- Required driver rest. Trips over 11 driving hours show a notice that ETAs assume continuous driving.
- Operating cost comparison

The app supports a decision; the driver remains responsible for it. The interface says so.
