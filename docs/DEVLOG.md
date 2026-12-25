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
