# Testing

| Level | Covers | Tool |
| --- | --- | --- |
| Domain | Every rule, boundary and tie-break | pytest, Hypothesis |
| Provider | Unit conversion, gaps, timeouts, 429, using recorded responses | pytest |
| API | Validation, response shape, error codes | pytest |
| Frontend | Slider logic, heatmap blending, wind direction, slow-frame check, states | Vitest |
| Browser | Plan a trip; move the slider with zero requests to the API; switch between 2D and 3D, and each way back to 2D; use the sheet and the trip form on a phone | Playwright |

## Cases that must exist

- **Thresholds:** just below, exactly on and just above each limit
- **Load:** 30,000 and 30,001 lb; 40,000 and 40,001 lb, in the matching wind bands
- **Always true:** more wind, rain, snow or load never lowers the level; miles by level add up to the route distance
- **Ranking:** each criterion deciding on its own; No Travel routes last; Unknown handling; no safe route
- **Time:** arrival on the hour and half hour; crossing time zones; daylight-saving changes
- **Weather units:** the test fails if the provider's reported units change
- **Structure:** the test fails if domain code imports Django or a provider
- **Departures:** each one equals planning that trip directly; closures near and far; the 7-day limit; a repeated hour

## Automated checks

Each push runs Ruff, mypy, pytest, ESLint, Prettier, TypeScript, Vitest, a production build and the browser tests, and starts the API's Docker image. Automated tests never call live services. Three separate scripts, run by hand, check the real ones: `scripts.check_live_routes`, `scripts.check_live_weather` and `scripts.check_live_plans`, which plans whole trips through a running API.

## Measured results

Compared with the [product targets](product.md#quality-goals).

**Whole plan, 2026-12-26.** The Docker image on a laptop in Dhaka, with live routes and weather, every 25 miles.

| Trip | New plan (target 6 s) | Repeated (target 300 ms) | Compressed size |
| --- | --- | --- | --- |
| Dallas - Fort Worth, 32 mi | 2.8 s | 23 ms | 5 KB |
| Chicago - Wilmington, 752 mi | 4.1 s | 98 ms | 58 KB |
| Miami - Seattle, 3,302 mi | **7.8 s** | **312 ms** | 141 KB |

Trips across the whole country miss the target. Most of the time is spent waiting for the routing service. Chicago - Buffalo, Kansas City - Denver and Minneapolis - Seattle took 5.3 to 5.5 s before the last speed improvements.

**Departure advisor, 2026-12-26.** Time added to a repeated plan on the same laptop: about 20 ms for the size of Chicago - Wilmington, and 90 ms for Miami - Seattle.

The three trips with the advisor took 2.8 s, 3.8 s and 7.0 s with live services. Every departure compared with a direct plan was the same.

**Hosting size, 2026-12-26.** The same image and laptop, limited to 512 MB and part of a processor. Chicago - Wilmington, one run each.

| Processor | New plan | Repeated | Ready after a start |
| --- | --- | --- | --- |
| 0.1 | 28.1 s | 1.7 s | 17 s |
| 0.5 | 6.8 s | 0.2 s | 2 s |
| 1 | 5.8 s | 0.1 s | 1 s |

Miami - Seattle with 0.1 took 63 s, and 5 s when repeated. It used 225 MB, and health checks kept answering.

Production should have at least 0.5.

**Staging server, 2026-12-26.** Render's free plan in Frankfurt, called from Dhaka, one run each.

| Trip | New plan | Repeated |
| --- | --- | --- |
| Dallas - Fort Worth | 2.7 s | 0.2 s |
| Kansas City - Denver | 8.2 s | not measured |
| Chicago - Wilmington | 10.8 s | 0.9 s |
| Miami - Seattle | over 16 s | 2.1 s |

This is faster than the local simulation, but over the 6 s target. The first Miami - Seattle attempt spent 16.4 s and was then refused by the weather limit, after three other new trips in the same minute. A minute later it finished in 7.8 s, using the routes already found.

### Before version 1.1.0

Staging on 2026-12-26, called from Dhaka. One run each.

| Trip | New plan (target 6 s) | Repeated |
| --- | --- | --- |
| Dallas - Fort Worth | 2.6 s | 0.3 s |
| Sacramento - Reno | 3.4 s | 0.4 s |
| Chicago - Wilmington | 5.7 s | 1.4 s |
| Miami - Seattle | **15.4 s** | 3.5 s |

In Chrome at 390 x 844 and 1440 x 900, the first trip was on screen 3.9 s after opening the page. Choosing another departure took 0.7 s and 1.8 s, 3D opened, and the accessibility scan found no violations.

### Setup from scratch

On 2026-12-26 the [README](../README.md) was followed in an empty Linux container with only Node.js 24 and uv. The app ran after 34 s, planned a live trip from Denver to Cheyenne, and every check except the browser tests passed. The container has no Chrome, so those ran on a laptop.

### Planner interface

Checked on 2026-12-26 with live data, in Chromium, at 1440 x 900, 375 x 812 and 812 x 375.

| Check | Result |
| --- | --- |
| Accessibility scan (axe, WCAG 2.2 AA) of a planned trip | No violations |
| Text contrast, calculated | At least 4.9:1 |
| Controls under 24 pixels tall on a phone | None |
| Compressed code | 85 KB, then 270 KB for the map and 143 KB for its background worker |

Not checked: other browsers, a real phone, and a screen reader.

### Before the first release

Checked on 2026-12-26 with live data, on a laptop.

| Unavailable service | What the user gets |
| --- | --- |
| Routing | "The routing service is not answering", after 3.6 s |
| Weather | "The weather service is not answering", after 4.3 s |
| Photon place search | Results from the second place search, in 0.9 s |
| Both place searches | "The place search is not answering" |

The failures were simulated with an unreachable address. Each error can be retried.

Requirements R1 to R3 and R5 to R7 were walked through in Chrome with a Chicago - Wilmington trip: a new plan took 3.8 s, gave three routes and 32 checkpoints with a forecast each, and the slider made no API requests. R4 is covered by the boundary tests.

**On staging, with the [weather relay](operations.md#set-up-the-weather-relay).** The same walkthrough passed in Chrome, and an accessibility scan (axe) found no violations at 1440 x 900 and 390 x 844.

| Trip | New plan (target 6 s) | Repeated |
| --- | --- | --- |
| Dallas - Fort Worth | 2.5 s | 0.3 s |
| Kansas City - Denver | 3.4 s | not measured |
| Chicago - Wilmington | 3.7 s | 1.2 s |
| Chicago - Wilmington, every 10 miles | 7.9 s | not measured |
| Miami - Seattle | **23.5 s** | 2.3 s |

Every weather request seen at the relay succeeded and used 3 ms of processing or less, of the 10 ms allowed. The opening trip was on screen 3 s after opening the page, with the server already awake.

The weather service allows 600 places a minute. Chicago - Wilmington needs 124 and Miami - Seattle most of them, so trips straight after a cross-country one are refused for up to a minute.

**On production, version 1.0.0.** R1 to R3 and R5 to R7 passed in Chrome on the live page; R4 is covered by the boundary tests. The accessibility scan again found no violations at both sizes. A trip from Honolulu to Dallas gets the message that no road connects them.

| Trip | New plan (target 6 s) | Repeated |
| --- | --- | --- |
| Dallas - Fort Worth | 2.6 s | not measured |
| Sacramento - Reno | 3.8 s | not measured |
| Wilmington - Chicago | **8.1 s** | 1.1 s |
| Miami - Seattle | **23.4 s** | not measured |

Chicago - Wilmington took between 3.7 s and 9.0 s over the day, so the free server's speed varies. For Miami - Seattle, all weather requests reached the relay within about 2 s; the rest of the time is routing and processing on the server.

### Faster long trips

Measured on 2026-12-26 after version 1.0.0. Most of the wait was the API's own processing, which a tenth of a processor makes about ten times slower. The largest part was walking the full road line, up to 36,000 points, again for each check.

Processing for a new trip, with recorded answers from the routing and weather services. Middle of five runs on a laptop.

| Trip | Before | After |
| --- | --- | --- |
| Dallas - Fort Worth | 67 ms | 47 ms |
| Sacramento - Reno | 178 ms | 94 ms |
| Denver - Salt Lake City | 482 ms | 229 ms |
| Kansas City - Denver | 628 ms | 317 ms |
| Chicago - Wilmington | 684 ms | 313 ms |
| Miami - Seattle | 2,082 ms | 899 ms |

Whole trip with live services, in the Docker image limited to a tenth of a processor. One run each, after a first trip.

| Trip | Before | After |
| --- | --- | --- |
| Kansas City - Denver | 17.9 s | 9.5 s |
| Chicago - Wilmington | 19.6 s | 13.1 s |
| Miami - Seattle | 53.9 s | 25.4 s |

Routes, times, risk, checkpoints and recommendations are identical in all six recorded trips. The drawn lines keep slightly different points within the same accuracy, and one heatmap lost 3 of 151 cells at its outer edge.

On the free server, called from Dhaka. The new version ran on staging and version 1.0.0 on production, one after the other. One run each.

| New trip (target 6 s) | Version 1.0.0 | New version |
| --- | --- | --- |
| Sacramento - Reno | 4.6 s | 3.5 s |
| Chicago - Wilmington | 8.0 s | 5.9 s |
| Kansas City - Denver | 8.0 s | 6.3 s |
| Miami - Seattle | 23.4 s, measured earlier | **13.5 s** |

With the weather already in memory, Chicago - Wilmington took 5.2 s and Kansas City - Denver 4.9 s. Staging and production share the weather limit, so testing one can make the other refuse trips.

### Heatmap

Checked on 2026-12-26 in Chrome, with a recorded storm trip and three longer recorded trips.

| Check | Result |
| --- | --- |
| Scripting for each slider step (target 8 ms) | 3.9 ms on average over 192 steps |
| Requests to the API while moving the slider and changing layers | None |
| Accessibility scan (axe, WCAG 2.2 AA), desktop and phone | No violations |

The speed is measured on a laptop with the production build, one step for each display frame. It includes React and the map library, but not the work of the graphics card. A slow phone was not measured.

### 3D view

Checked on 2026-12-26 in Chrome with the production build, on a laptop with an old, slow graphics card. The trips are the recorded storm trip and a live Chicago - Wilmington plan.

| Check | Result |
| --- | --- |
| Frames a second, phone size (390 x 844) | 61, and 60 with the processor slowed 4 times |
| Frames a second while playing, phone size | 46 |
| Frames a second, desktop size (1440 x 900) | 28 |
| Time to the route cards, before and after adding 3D | 518 ms and 505 ms |
| Time to the 2D map with the truck, before and after | 2,255 ms and 2,122 ms |
| Extra download before switching to 3D | 1 kB compressed |
| Download when switching to 3D | 138 kB compressed, and the terrain in view |
| Accessibility scan (axe, WCAG 2.2 AA), one desktop and two phone sizes | No violations |

The two times are the middle of seven runs at phone size with the processor slowed 4 times and a recorded plan. The differences are within normal variation. **A real phone was not measured.** Its graphics card can be slower or faster than this laptop's.
