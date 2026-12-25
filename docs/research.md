# Research

Options considered and tests run on 2026-12-25, before implementation.

## Routing

| Option | Result |
| --- | --- |
| **OSRM public server** (chosen) | No key, long distances, time for each road segment. Uses a car profile. |
| openrouteservice hosted API | Has a truck profile, but [limits alternative routes to 100 km](https://giscience.github.io/openrouteservice/hosted-api-restrictions) |

OSRM, asked for three alternatives:

| Trip | Routes returned |
| --- | --- |
| Denver - Chicago | 2 (1,005 and 1,113 mi) |
| Dallas - Minneapolis | 2 (939 and 987 mi) |
| Los Angeles - New York | 2 (2,794 and 2,780 mi) |
| Seattle - Boise | 1 (492 mi) |
| Dallas - Houston | 1 (239 mi) |

**Conclusion:** the app must generate the missing routes. Forcing a route through a point beside the direct line worked: the best Seattle - Boise result took 1.25x the time with 60% overlap, and the best Dallas - Houston result took 1.33x with 25% overlap. Using real cities as those points should give more natural routes and readable names, but is **not tested yet**.

## Weather

**Open-Meteo** (chosen): no key, hourly forecasts up to 16 days, many locations in one request.

- 300 locations in one request took about 2 s.
- After roughly 770 locations in quick succession, a request was refused with HTTP 429. The [free limit](https://open-meteo.com/en/terms) is 600 calls a minute, so locations appear to count individually.
- Open-Meteo warns that shared hosting providers may be limited sooner.
- With `precipitation_unit=inch`, snowfall is returned in inches, not centimetres.
- Rain, showers and snow are totals for the [preceding hour](https://open-meteo.com/en/docs). Wind is an instant value.
- The free service is for non-commercial use. Commercial use needs a paid plan.

**Conclusion:** share data between nearby points, cache it, and plan for refusals.

## Place search

**Photon** (chosen): no key, and it returned matches in about 1 s. Many places share a name, so results must show the state.

## Heatmap

| Option | Result |
| --- | --- |
| Heatmap plugins (`leaflet.heat`, MapLibre heatmap layer) | Show how dense points are, so colour changes with spacing and zoom |
| **Interpolated canvas over MapLibre** (chosen) | Colour always represents a weather value |

## 3D map

| Need | Choice | Tested |
| --- | --- | --- |
| Base map | OpenFreeMap | Style loads with no key; other sites may use it |
| Terrain | Public elevation tiles on AWS (Terrarium format) | Tile loads with no key; other sites may use it |
| Rain, snow, wind and truck | Three.js inside the MapLibre scene | [Documented by MapLibre](https://www.maplibre.org/maplibre-gl-js/docs/examples/add-3d-tiles-3d-objects-and-models-using-threejs/); speed not tested yet |
| Wind direction | Open-Meteo `wind_direction_10m` | Returned with the forecast |

## Ideas not taken forward

- **Decorative 3D, such as a spinning globe or landing page:** delays the answer and shows no trip data.
- **Redis, job queues or microservices:** one API instance answering short requests does not need them.

- **Chat assistant:** the rules are exact, so a direct answer is clearer.
- **Our own routing engine:** too much work for no user benefit here.
- **Risk scoring in the browser:** would duplicate the safety rules.
