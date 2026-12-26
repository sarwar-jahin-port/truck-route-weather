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

**Conclusion:** the app must generate the missing routes. Forcing a route through a point beside the direct line worked: the best Seattle - Boise result took 1.25x the time with 60% overlap, and the best Dallas - Houston result took 1.33x with 25% overlap. Using real cities as those points should give more natural routes and readable names; see below.

### Generating routes through cities

Tested on 22 live trips. The rules were tuned on the first 10; the other 12 were new.

- The first version found three routes for 9 of the first 10 trips. After tuning, all 10 passed with 19 extra requests instead of 25.
- The new trips then exposed two faults: short trips had too few cities beside them, and a route containing 86% of another was accepted. Both were fixed, and all 22 trips pass.
- Finding routes took 3 to 8 s, mostly because the [server's terms](https://www.fossgis.de/arbeitsgruppen/osm-server/nutzungsbedingungen/) allow one request a second. Asking for several routes in one request gives the same routes and lowered this to 3 to 5.5 s in the US.

Trips around Chicago and Wilmington, Delaware also pass. Some trips have too few distinct routes and return an error:

| Trip | Distinct routes found | Reason |
| --- | --- | --- |
| Detroit - Buffalo | 2 | Without Canada, all traffic shares the road along Lake Erie |
| Dhaka - Chattogram | 1 | The other quick routes cross India |
| Seattle - Anchorage | 1 | One main corridor |

### Borders and winter closures

OSRM ignores both. In December it sent one San Francisco - Salt Lake City route over Tioga Pass, which was closed, and some Chicago - Boston and Chicago - Buffalo routes through Canada.

- Country outlines come from Natural Earth (public domain). Six US highways beside the border were measured to set the margin, along with four routes that really do cross Canada. A highway in Bangladesh then showed that the outlines can be 2 miles off, so the margin was raised from 1 to 2.5 miles.
- Closing dates come from state and park agencies, partly through a list that quotes them. The sources are named in `winter_closures.json`.

The terms also require the app to identify itself and credit OpenStreetMap.

## Weather

**Open-Meteo** (chosen): no key, hourly forecasts up to 16 days, many locations in one request.

- 300 locations in one request took about 2 s.
- After roughly 770 locations in quick succession, a request was refused with HTTP 429. The [free limit](https://open-meteo.com/en/terms) is 600 calls a minute, and the response headers confirm that each location counts as one call. They also give the time the limit resets.
- 14 days is the longest forecast that costs one call per location. All fields had values for the whole period in 10 places on four continents.
- More than about 5 calls at the same moment are also refused, with "Too many concurrent requests". Of 6 at once, one was refused and the others took up to 7 s; 4 at once took 1 s each.
- Open-Meteo warns that shared hosting providers may be limited sooner, and this happened on the staging server. After several quiet minutes the first trip was refused with a wait of an hour or more, while the full allowance was available from another connection. Render's [outbound addresses are shared](https://render.com/docs/outbound-ip-addresses) by all its customers in a region, and the free service allows [10,000 calls a day](https://open-meteo.com/en/pricing) for each address.
- The cheapest paid plan costs $29 a month, has no limit a minute, hour or day, and is not tied to an address.
- With `precipitation_unit=inch`, snowfall is returned in inches, not centimetres.
- Rain, showers and snow are totals for the [preceding hour](https://open-meteo.com/en/docs). Wind is an instant value.
- The free service is for non-commercial use. Commercial use needs a paid plan.

**Conclusion:** share data between nearby points, cache it, and plan for refusals.

## Place search

**Photon** (chosen): no key, and it returned matches in about 1 s. Many places share a name, so results must show the state. Without limits it also returns countries and rivers, so only cities, streets and addresses are requested, with a mild preference for the US.

From the hosted server every search failed at once, so there is a second service. **Open-Meteo geocoding** (fallback): no key, worldwide, understands "Denver, CO" and ZIP codes, but has no street addresses. Parks and airports have to be filtered out. It finds nothing for "Denver CO", so a comma is tried before the last one or two words.

## Hosting

Compared on 2026-12-26 for the first release. The project uses free services only. The API needs an outbound address that is not shared first, then speed, then no sleeping.

**Decision:** stay on Render, and send weather requests through a small Cloudflare Worker. Open-Meteo's [terms](https://open-meteo.com/en/terms) suggest this for apps on Render, because it counts Workers by their owner. It is free, needs no server to maintain, and the API did not have to change. Render still sleeps and is slow. On staging every trip then worked, within the limit of 600 places a minute. If this stops working, Google Cloud is the next choice.

| Host | Own address | Processor | Sleeps | Card needed | Notes |
| --- | --- | --- | --- | --- | --- |
| **[Google Cloud e2-micro](https://docs.cloud.google.com/free/docs/free-cloud-features)** (next choice) | Yes | A quarter, with [30-second bursts](https://docs.cloud.google.com/compute/docs/general-purpose-machines) to two | No | Yes | For the first 90 days a trial account cannot be billed, and its credit also covers a faster machine near the routing service. After that it stops unless upgraded; the free machine is in the US only |
| [Oracle Cloud](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm) | Yes | Two Arm cores | No | Not confirmed | Free machines can be out of stock, and idle ones can be taken back |
| [Northflank](https://northflank.com/pricing) | Not on the free plan | Up to $20 of use a month; half a processor with 1 GB is $12 | No | [Yes](https://northflank.com/docs/v1/application/billing/pricing-on-northflank) | Simplest move, but may be refused like Render |
| Render (staging today) | No | About a tenth | After 15 minutes | No | New trips are often refused |
| [Koyeb](https://www.koyeb.com/docs/reference/instances) | Not checked | A tenth | After 1 hour | Not checked | As slow as Render |
| [Cloudflare](https://developers.cloudflare.com/workers/platform/limits/) for the whole API | - | 10 ms per request | No | Not confirmed | Too little for planning a trip. Containers need a [paid plan](https://developers.cloudflare.com/containers/platform/pricing/) |
| [Hugging Face Spaces](https://huggingface.co/docs/hub/spaces-overview) | Not checked | Two | Yes | - | Docker now needs a paid plan |

A virtual machine needs more setup than the others: Docker, HTTPS and updates.

**Other weather sources**, to avoid the limit without moving:

- The US National Weather Service gives rain and snow as totals for up to 6 hours, which hides the worst hour.
- [WeatherAPI](https://www.weatherapi.com/pricing) counts by key, but its free plan covers 3 days and one place per call. A long trip needs hundreds of places.
- The visitor's browser could fetch the forecast, since Open-Meteo allows that and each visitor has their own allowance. It needs no card, but adds a step to planning, and the API would have to accept weather from the browser.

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
| Rain, snow, wind and truck | Three.js inside the MapLibre scene | [Documented by MapLibre](https://www.maplibre.org/maplibre-gl-js/docs/examples/add-3d-tiles-3d-objects-and-models-using-threejs/); speeds are in [testing.md](testing.md#3d-view) |
| Wind direction | Open-Meteo `wind_direction_10m` | Returned with the forecast |

## Ideas not taken forward

- **Decorative 3D, such as a spinning globe or landing page:** delays the answer and shows no trip data.
- **Redis, job queues or microservices:** one API instance answering short requests does not need them.

- **Chat assistant:** the rules are exact, so a direct answer is clearer.
- **Our own routing engine:** too much work for no user benefit here.
- **Risk scoring in the browser:** would duplicate the safety rules.
