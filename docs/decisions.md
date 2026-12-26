# Design decisions

Choices where the product rules leave room for interpretation, or where the obvious approach is wrong. Made before implementation; an entry is updated if building it proves it wrong.

## 1. Routes with No Travel miles always rank last

Routes are ranked by fewest Severe miles, then fewest High miles, lowest average risk and shortest time. On its own, that order could pick a route that is unsafe to drive, because No Travel miles are not counted as Severe. Routes with any No Travel miles therefore rank below all others. If every route has them, none is recommended.

## 2. Boundary values take the higher risk level

The risk threshold ranges share endpoints: 0.25 in/hr of rain is in both Moderate and High. The higher level is used. The exceptions are the No Travel limits for rain and snow, which apply only above the stated value: exactly 1.00 in/hr of rain and exactly 3.0 in/hr of snow are Severe, not No Travel.

## 3. Rain and snow use the hour that contains the arrival

Open-Meteo reports rain and snow as the total of the *preceding* hour, but wind as an instant value. For a 14:20 arrival, rain and snow come from the 15:00 value and wind from the nearest hour, 14:00.

## 4. Rain includes showers

Open-Meteo's `rain` excludes convective showers. The rain rate used for scoring is `rain + showers`.

## 5. Missing weather is Unknown, never Low

A gap in the forecast must not look like safe conditions.

## 6. The heatmap shows values, not point density

Common heatmap plugins add up nearby points, so colour depends on spacing and zoom. This one interpolates the weather values, so a colour always means the same severity.

## 7. Risk rules exist only on the server

One implementation, in plain Python with no framework or network code. The frontend displays results and never re-applies a threshold.

## 8. Routes with Unknown weather rank below complete ones

Otherwise a route could win because its bad weather is missing from the forecast. Such a route still ranks above one with No Travel miles, and carries a warning if recommended.

When several routes have gaps, their Unknown miles count as Severe. Otherwise the route with the least data would look the safest.

## 9. Missing routes go through real cities

The routing service rarely offers three alternatives. Going through a city beside the corridor gives natural routes with readable names. Tested on 22 trips from 32 to 3,300 miles; all gave three distinct routes. See [research.md](research.md#generating-routes-through-cities).

## 10. The slider starts at departure

Starting at the current time would be useless for a trip that leaves in three days. The actual date and time are always shown.

## 11. No application database

There are no accounts or saved trips, so a database would add setup and failure points without helping the user.

## 12. 3D shows data, and never blocks the answer

Terrain, weather and the truck all represent the trip. The 3D view loads after the 2D map and can be turned off, because drivers may use older phones.

## 13. No saved or sample results

A safety tool must not present invented or outdated conditions as real. When a provider fails, the app shows the last real result with its age, or an error.

## 14. One API process with an in-memory cache

It is enough for the expected traffic and has nothing extra to run. The cost is that a restart empties the cache. Move to Redis when a second process is needed.

## 15. Weather requests go through a relay online

Open-Meteo limits free use by address, and the host's addresses are shared with other apps. Its terms suggest Cloudflare Workers for this case. The relay only passes requests on, so the API works the same with or without it. The cost is one more service to deploy, and a slightly longer request.
