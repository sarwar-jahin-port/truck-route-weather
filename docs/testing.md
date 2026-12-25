# Testing

| Level | Covers | Tool |
| --- | --- | --- |
| Domain | Every rule, boundary and tie-break | pytest, Hypothesis |
| Provider | Unit conversion, gaps, timeouts, 429, using recorded responses | pytest |
| API | Validation, response shape, error codes | pytest |
| Frontend | Slider logic, heatmap blending, states | Vitest |
| Browser | Plan a trip; move the slider with zero requests to the API; switch between 2D and 3D | Playwright |

## Cases that must exist

- **Thresholds:** just below, exactly on and just above each limit
- **Load:** 30,000 and 30,001 lb; 40,000 and 40,001 lb, in the matching wind bands
- **Always true:** more wind, rain, snow or load never lowers the level; miles by level add up to the route distance
- **Ranking:** each criterion deciding on its own; No Travel routes last; Unknown handling; no safe route
- **Time:** arrival on the hour and half hour; crossing time zones; daylight-saving changes
- **Weather units:** the test fails if the provider's reported units change
- **Structure:** the test fails if domain code imports Django or a provider

## Automated checks

Each push runs Ruff, mypy, pytest, ESLint, Prettier, TypeScript, Vitest and a production build, and starts the API's Docker image. Automated tests never call live services. Two separate scripts, run by hand, check the real ones: `scripts.check_live_routes` and `scripts.check_live_weather`.

## Measured results

None yet. Performance against the [product targets](product.md#quality-goals) will be recorded here with the date, device and trip used.
