# Development log

What was done, why, and how it was checked. Newest entry first. Times are Asia/Dhaka (UTC+6).
Design choices are explained in [decisions.md](decisions.md).

<!--
Entry format, one per reviewed piece of work:

## YYYY-MM-DD HH:MM: Title
- **Done:**
- **Why:**
- **Checked:** what was run and the result, including failures
- **Open:** known gaps or follow-ups
-->

## 2026-12-26 18:02: Ready for version 1.1.0

- **Done:** Completed the README with screenshots, decisions, measured results, limits and next steps. Followed it in an empty container, where the app ran after 34 s.
- **Fixed on the way:** Browser tests failed on some pushes to GitHub, although the app was right.
  - GitHub's machines have no graphics card, so the 3D view correctly returned to 2D during a test that needed 3D. That test now gives the 3D code a steady clock. Returning to 2D has its own test.
  - The slider's speed test shared the processor with a 3D test. It now runs alone, after the others.
- **Checked:** Staging has the phone layout and the departure advisor. Chicago - Wilmington took 5.7 s and Miami - Seattle 15.4 s there.
- **Open:** A real phone, Safari and Firefox.

## 2026-12-26 17:37: Departure advisor

- **Done:** Each plan now says whether leaving later is safer, for example "Leave 4 h later: High risk miles drop from 50 to 0". Any of the next 48 hours can be compared and chosen.
- **Why:** The best route through a storm is often the same road a few hours later.
- **Built:**
  - Every hour is scored with the existing rules in the same request, using the forecast already fetched.
  - A later time is suggested only if it avoids High or worse weather.
- **Checked:**
  - All 49 departures equal planning each trip directly, also on three live trips. Choosing one live took 0.3 s.
  - It adds about 20 ms to a 750-mile trip and 90 ms across the country.
- **Fixed on the way:**
  - Routes were remembered by calendar day, so another day started a new search that could find other routes. They are now remembered by the winter closures near the trip.
  - On phones 320 px wide, the results were cut off at the right.
- **Open:** Earlier departures than the chosen one are not compared.

## 2026-12-26 17:15: Phone layout like a navigation app

- **Done:** On phones the map fills the screen. The trip, kinds of weather, time and answer float on it, and details come up in a sheet. A button leaves only the map.
- **Why:** The map had a third of the screen, the answer needed scrolling, and first-time users were not told where to enter a trip.
- **Built:**
  - The sheet uses the browser's own scrolling and snapping instead of a drag library.
  - The recommendation names the worst weather on the way. Wording is plainer: "Find the safest route", "Weather along route 1", average risk "of 4".
  - The app can be added to the home screen.
- **Checked:**
  - Screens of 320, 390 and 844 px wide and a desktop, with loading, error and no-safe-route states. The accessibility scan finds no violations.
  - New browser tests cover the sheet, the full-screen map and planning a trip on a phone.
- **Fixed on the way:** Choosing the worst weather could raise the sheet over the map. Turning the phone upright could open the form, and turning it sideways left the route outside the map.
- **Open:** Not tried on a real phone or in Safari.

## 2026-12-26 17:00: 3D view

- **Done:** The map can switch to 3D: real terrain, a truck that drives along the route with the slider, and moving rain, snow and wind from the forecast.
- **Why:** Mountain passes and the timing of a storm are easier to see.
- **Built:**
  - MapLibre draws the terrain, and one Three.js layer in the same scene draws the truck and the weather. The graphics card looks up the forecast for each drop, so a new hour costs almost nothing.
  - The app returns to 2D by itself when 3D stays slow, cannot load, or loses the graphics card. If that happens in 2D, the map is now drawn again.
- **Checked:**
  - 60 frames a second at phone size and 28 at desktop size, on a laptop with an old graphics card. The first result takes as long as before. Results are in [testing.md](testing.md#3d-view).
  - The slow-device check worked for real when two browsers shared the graphics card.
  - Unit tests compare every cell with the plan and check the wind direction. Browser tests cover switching, missing terrain, reduced motion and each way back to 2D.
- **Fixed on the way:** The switch was first in the bottom corner, where the open credits covered it on phones.
- **Open:** Speed on a real phone is not measured.

## 2026-12-26 16:32: Speed measured on staging

- **Done:** Timed the faster version on staging against version 1.0.0 on production.
- **Checked:**
  - Trips of 600 to 750 miles take about 6 s instead of 8 s, and Miami - Seattle 13.5 s instead of 23 s. Results are in [testing.md](testing.md#faster-long-trips).
  - The staging page passes the requirement walkthrough and the accessibility scan.
- **Open:**
  - Cross-country trips still miss the 6 s target.
  - The first trip after a start is slow. On production it took 21 s for 32 miles, probably because the server had to wake up.

## 2026-12-26 16:18: Faster long trips

- **Done:** Less than half the processing for long trips, with the same routes and risk.
- **Why:** New trips of 750 miles took 8 to 9 s in production, and cross-country ones 23 s. The target is 6 s.
- **Built:**
  - Points along a route are found once, using the distances that the routing service already sends.
  - Checks for repeated roads and lines for the map skip work that cannot change the result.
  - Large answers are read with `orjson`, and complete forecasts are checked in one step.
- **Checked:**
  - Limited to a tenth of a processor, Miami - Seattle went from 54 to 25 s and Chicago - Wilmington from 20 to 13 s. Results are in [testing.md](testing.md#faster-long-trips).
  - Compared the full answers for six recorded trips before and after.
  - 305 backend tests pass, two of them new.
- **Open:**
  - Not measured on the real server yet. Cross-country trips will probably still miss the target.
  - The first trip after a start also loads the map data, which takes about half a second of a full processor.

## 2026-12-26 15:56: Version 1.0.0 is live

- **Done:** Released `v1.0.0` to production and tested the [live app](https://truck-route-weather-live.onrender.com).
- **Checked:**
  - The page passes the requirement walkthrough and the accessibility scan. Results are in [testing.md](testing.md#before-the-first-release).
  - The relay's live log shows production's weather requests arriving and succeeding.
  - The live API accepts the live page, but not staging's.
- **Open:**
  - Long trips miss the 6 s target: 8 to 9 s for 750 miles, 23 s across the country. Weather is a small part of that.
  - Not tested on a real phone, only at phone size in Chrome.

## 2026-12-26 15:42: Production setup

- **Done:** The configuration and setup steps for production, and the live link in the README.
- **Decided:**
  - Production has its own file, so a push to `dev` cannot create or change it.
  - The addresses end in `-live`, because the plain name is already used by someone on Render.
- **Checked:** Both files match Render's published schema. With the production settings, the API image planned a live trip, refused other host names and did not accept staging's page. The frontend build calls only the production API.
- **Open:** Production is created after the merge into `main`. Until then the live link does not work.

## 2026-12-26 15:23: Staging works with the weather relay

- **Done:** Tested the deployed relay with real trips and walked through every requirement on staging. Place search now finds "Wilmington Delaware" without a comma.
- **Why:** Before the relay, almost every new trip on staging was refused. The search problem only shows online, where the second place search answers.
- **Checked:**
  - Five trips planned, from Dallas - Fort Worth to Miami - Seattle. The relay's live log shows the API's requests arriving and succeeding.
  - No accessibility violations. Results are in [testing.md](testing.md#before-the-first-release).
  - 303 backend tests pass, and the search fix works against the real service.
- **Open:**
  - The search fix is not on staging yet.
  - Cross-country trips take far longer than the target, and use up a minute's weather allowance.
  - The server still sleeps after 15 minutes without visitors.

## 2026-12-26 14:57: Weather relay

- **Done:** A small Cloudflare Worker that passes forecast requests on to Open-Meteo, and the steps to set it up.
- **Why:** Open-Meteo refuses trips from the shared addresses of the host, and counts Cloudflare Workers by their owner instead.
- **Decided:**
  - The API stays where it is. A free Worker may use only 10 ms of processing for each request, too little to plan a trip.
  - The relay needs a key, serves only forecasts, and keeps no logs.
- **Checked:**
  - 9 tests cover the key, the path, refusals and outages.
  - In Cloudflare's local runtime, four live trips were planned through it, from Dallas - Fort Worth to Miami - Seattle. A real refusal reached the user with its waiting time.
- **Open:**
  - Not deployed. Only a deployed relay can show that Open-Meteo counts it separately.
  - Render still sleeps when idle and is slow.

## 2026-12-26 02:33: Free hosting compared before the first release

- **Done:** Compared six free hosts and three other ways to get weather data. Checked the requirements and each outage locally.
- **Why:** New trips on staging are still refused, because the weather service counts requests by address and the host shares its addresses.
- **Checked:**
  - One new trip on staging was refused today.
  - Every requirement works locally with live data, and every outage gives a clear message. See [testing.md](testing.md#before-the-first-release).
- **Open:**
  - The host has to be chosen. See [research.md](research.md#hosting).

## 2026-12-26 02:10: Weather heatmap and forecast slider

- **Done:** Shaded weather along the routes for 48 hours, with a slider, play button, truck marker and a choice of overall risk, wind, rain or snow.
- **Why:** A driver can see the storm move, and where the truck is when it does.
- **Decided:**
  - Wind, rain and snow use the limits from the API, so the shading and the cards cannot disagree about a level.
  - The browser tests use the Chrome that is already installed, a recorded trip and a plain map, so they need no outside service.
- **Checked:**
  - 75 frontend tests and 3 browser tests pass. One of them confirms that the slider makes no API requests.
  - Each slider step takes 3.9 ms of scripting, against a target of 8 ms.
  - The tests found that a value exactly on a limit could be painted one level too low. It is fixed.
  - Looked at a live trip and recorded trips on desktop, tablet and phone sizes.
- **Open:**
  - Not checked on staging, a real phone, other browsers or a screen reader.
  - On a small map the key shows letters only.

## 2026-12-26 01:47: Planner interface

- **Done:** Trip form with place search, recommendation, route cards, checkpoint list, map, and the loading, error, stale and No Travel states.
- **Why:** This is the first part a driver can use.
- **Decided:**
  - The recommendation is drawn as a highway guide sign, because drivers read those at a glance.
  - On phones the map stays visible above the panel, instead of a sheet that has to be dragged.
  - API types are generated, and the checks fail when they are out of date.
- **Checked:**
  - Planned trips through a real storm forecast over Donner Pass, and Chicago - Wilmington, on desktop and phone sizes. The storm trip showed all five risk levels.
  - 51 frontend tests pass. Five deliberate mistakes in the code were all caught.
  - An accessibility scan found no violations. See [testing.md](testing.md#planner-interface).
- **Open:**
  - Not checked on staging, a real phone or a screen reader.
  - A checkpoint list is long on trips over 1,000 miles with 10-mile spacing.

## 2026-12-26 01:31: Honest waiting times and free hosting

- **Done:** The weather limit message now gives the real wait. After a refusal the API tries again within 5 minutes instead of up to an hour.
- **Why:** "Try again in a minute" was wrong when a daily limit was reached, and a host can call from several addresses.
- **Decided:** The project uses free services only. Hosting is compared again before the first release, once the product is complete.
- **Checked:** 296 tests pass, including one for each length of wait. Not yet run on the server.
- **Open:** New trips on staging can fail while the shared weather allowance is used up.

## 2026-12-26 01:22: Staging retest

- **Done:** Retested the fixes on the server, and measured the weather limit there with one trip a minute.
- **Why:** Both fixes had only been tested locally.
- **Checked:**
  - Place search works online for cities, "Denver, CO" and ZIP codes, in about 0.35 s. Street addresses are not found.
  - A visitor is stopped after 60 searches in a minute, and faked addresses do not help.
  - **No new trip could be planned:** the weather service refused all 6 that needed it. An hour earlier, trips worked. See [research.md](research.md#weather).
- **Open:**
  - The free weather service is not dependable from this host. A host with its own address would avoid this.
  - Minneapolis - Buffalo has only two distinct routes.

## 2026-12-26 01:03: Fixes for problems found on staging

- **Done:** Place search falls back to Open-Meteo when Photon fails. Request limits now identify visitors by the address Cloudflare reports, instead of counting proxies.
- **Why:** Online, place search always failed and the request limit never applied.
- **Checked:**
  - 293 tests pass.
  - In the image, with Photon made to fail, cities, "Denver, CO" and a ZIP code are found.
  - A visitor is stopped after 60 searches even when faking another address, and a second visitor is not affected.
- **Open:** Neither fix has run on the server yet. Street addresses are not found while Photon refuses. Why it refuses is not confirmed.

## 2026-12-26 01:00: Staging online

- **Done:** Both apps run on Render from `dev`. Planned real trips against the online API.
- **Why:** To find what only fails on a real server.
- **Checked:**
  - The page loads and connects to the API. Other error answers and the API reference work.
  - Four trips return three routes with complete weather. Times are in [testing.md](testing.md#measured-results).
- **Open:**
  - **Place search fails online.** Every search returns `places_unavailable` within 0.3 s, while the same request works from a home connection. Photon probably refuses the host's addresses; the server log has to confirm it.
  - **The limit for each visitor does not work online.** 66 requests in a row were all accepted, where 60 should be the most. Render seems to pass the visitor's address differently than assumed.

## 2026-12-26 00:42: Staging configuration

- **Done:** Described both apps for Render in one file. Measured the API at three hosting sizes.
- **Why:** Hosting problems should appear before the interface is built on top.
- **Changed:** The frontend moves from Vercel to Render, so there is one account and one configuration. Staging uses the free plan to avoid cost, although a new trip took 28 s with a tenth of a processor. Production needs a paid instance.
- **Checked:**
  - The file is valid against Render's published schema.
  - Locally, a production build of the page reached the image from another address, and other sites were refused.
  - A visitor who fakes an address is still limited, and a second visitor is not affected.
  - GitHub's automated checks pass on `dev`.
- **Open:** Nothing is online yet. Speed, the weather limit and the visitor's address have to be checked on the server.

## 2026-12-26 00:05: Trip API

- **Done:** One request now returns a complete plan: three ranked routes with weather at each checkpoint, a recommendation, 49 hours of heatmap and the legend. Added place search with time zones, input checks, one error format, request limits, route caching and a generated API reference.
- **Why:** The frontend needs a single answer it can show without deciding anything about risk.
- **Changed:**
  - Route search asks for several routes in one request, because the server allows one request a second.
  - No route is recommended when there is no forecast at all. Before, the fastest one was.
- **Checked:**
  - 283 tests pass, including one for each error code and one that compares answers with the reference.
  - Live, in the Docker image: Chicago - Wilmington took 4.1 s, and 98 ms when repeated. All 13 US trips still find three distinct routes.
  - The first attempt sent 6 weather calls at once and the service refused some. A direct test showed that 4 at once is safe.
- **Open:** Miami - Seattle takes 7.8 s, over the 6 s target. The free weather limit allows about three new trips a minute. Speed and limits on the hosted server are untested.

## 2026-12-25 23:40: Weather at each checkpoint

- **Done:** Built the Open-Meteo client, the choice of the right forecast hour, shared grid cells, and a store that reuses recent forecasts.
- **Why:** Every checkpoint needs the weather for its own arrival time, within a free limit of 600 places a minute.
- **Checked:**
  - 214 automated tests pass, covering gaps, changed units, timeouts, rate limits and old forecasts.
  - Los Angeles - New York every 10 miles, leaving in 7 days, needs 319 cells and 1.6 s, with no gaps.
  - 102 arrival times in three time zones match the forecast table published for the local time.
  - After a real refusal by the service, no call was made until the limit reset, and then only the missing cells were fetched.
- **Open:** One early test request returned an error that was not recorded. It has not happened again.
- **Open:** During a full outage, each request waits for the timeout twice before old data is used. The timeout is set in phase 5.

## 2026-12-25 23:33: Risk rules and route ranking

- **Done:** Built the risk level for a checkpoint, the summary of a route, the ranking of routes and the reasons shown to the driver.
- **Why:** These rules decide which route is recommended, so they are kept in one place and tested on their own.
- **Checked:**
  - 172 automated tests pass, with values just below, on and just above every limit.
  - 30 deliberate mistakes, such as moving a limit or swapping two ranking steps, were each caught by a test.
  - A trial on the live forecast ranked three Chicago - Wilmington routes and explained the choice.
- **Changed:** Unknown miles now count as Severe when routes with gaps are compared. The first design could prefer the route with the least data.

## 2026-12-25 23:25: Borders and winter closures

- **Done:** Routes that leave the country without need, or use a mountain road closed for the winter, are now rejected and replaced.
- **Why:** The routing service ignores both. It offered Tioga Pass in December and shortcuts through Canada.
- **Checked:**
  - 85 automated tests pass.
  - The first 10 trips, San Francisco - Salt Lake City and all trips around Chicago and Wilmington still give three routes. Rechecked against more detailed outlines, none of them cuts through another country or uses a listed pass.
  - The first border margin wrongly rejected the main highway from Dhaka to Chattogram. The outlines are up to 2 miles off there, so the margin was widened.
- **Open:** Some trips now have fewer than three routes and return an error, such as Detroit - Buffalo.
- **Open:** The closure list covers only the US and uses usual dates, not live reports.

## 2026-12-25 23:05: Routes, checkpoints and ETAs

- **Done:** Built the OSRM client, the search for three distinct routes, and checkpoints with arrival times. Bundled a worldwide list of cities.
- **Why:** OSRM alone never returned three routes, so the app has to find the rest.
- **Checked:**
  - 61 automated tests pass, using recorded responses.
  - All 22 live trips give three distinct routes, and checkpoint lengths add up to each route's distance.
  - New trips exposed two faults that the tuning trips had hidden: short trips failed, and one route contained most of another. Tests exposed a third: a return along the same road could go unnoticed. All are fixed.
  - Trips around Chicago and Wilmington pass, as do 5 of 7 trips outside the US.
  - A trial against the live forecast shows the routes face different weather. For a Chicago - Wilmington trip leaving on the afternoon of December 27, the fastest route had about 50 High-risk miles and the southern route none.
- **Open:** Route search takes 3 to 8 s, which can exceed the 6 s target for a whole plan. To be handled in phase 5.

## 2026-12-25 22:48: Foundation

- **Done:** Set up the Django API with a health check, the React app that shows whether the API is reachable, their checks, the API's Docker image and GitHub Actions.
- **Why:** Every later phase needs a running base where mistakes are caught automatically.
- **Checked:**
  - All backend and frontend checks pass locally.
  - The image runs as a non-root user, answers the health check, rejects unknown hosts and refuses to start without a secret key.
  - In a browser, the page connects to the API, explains an outage and recovers.
- **Open:** GitHub Actions has not run yet. TypeScript stays on 6.0 because typescript-eslint does not support 7 yet.

## 2026-12-25 22:40: Implementation plan

- **Done:** Wrote the phase-by-phase [implementation plan](implementation-plan.md). Changed the workflow to one lasting branch per area of work.
- **Why:** Each phase needs a clear finish line. Fewer, longer-lived branches keep related work together.
- **Checked:** Links between documents, and that every requirement belongs to a phase.
- **Open:** Phase 2 may change if routes through nearby cities do not work well.

## 2026-12-25 22:33: 3D view and scope refinement

- **Done:** Added the 3D view to the design. Removed saved example results. Defined how provider calls are limited and traced. Added decisions 12 to 14.
- **Why:** Terrain and moving weather make route risk easier to read. Everything shown should be real.
- **Checked:** The base map style, an elevation tile and wind direction all load without a key.
- **Open:** 3D speed on phones is untested.

## 2026-12-25 22:27: Design documents

- **Done:** Wrote the product, research, architecture, backend, frontend, testing and operations documents. Added decisions 8 to 11.
- **Why:** Agreeing on behaviour and structure is cheaper before code exists.
- **Checked:** Links between documents, and that the diagrams parse.
- **Open:** Routes through nearby cities and all performance targets are still unproven.

## 2026-12-25 22:15: Project setup and API research

- **Done:** Evaluated routing, weather and geocoding APIs. Recorded the first design decisions. Set up the repository, this log and the [branching workflow](../CONTRIBUTING.md).
- **Why:** The design depends on free third-party APIs, so their real behaviour had to be known before writing code.
- **Checked:**
  - OSRM, 5 US city pairs: 3 returned two routes and 2 returned one. None returned three, so the app must generate the missing routes.
  - Open-Meteo: 300 locations in one request took about 2 s. A later request, after roughly 770 locations in quick succession, was refused with HTTP 429.
  - Open-Meteo in inch mode already returns snowfall in inches.
  - Photon returned matches for a US city search.
- **Open:** Generating a third route through nearby cities is untested. Weather limits have not been tested from a hosted server.
