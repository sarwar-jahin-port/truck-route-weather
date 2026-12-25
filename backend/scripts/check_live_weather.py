"""Get the real forecast for a coast-to-coast trip. Run by hand; automated tests never do this.

uv run python -m scripts.check_live_weather
"""

import sys
import time
from datetime import UTC, datetime, timedelta

import httpx

from planner.domain.checkpoints import place_checkpoints
from planner.domain.geo import Coordinate
from planner.domain.grid import MAX_CELLS, grid_for
from planner.domain.ranking import ScoredRoute, rank, recommend, summarize
from planner.domain.risk import assess
from planner.providers.map_data import load_map_data
from planner.providers.rate_limit import RateLimiter
from planner.providers.routing import OsrmClient
from planner.providers.weather import OpenMeteoClient
from planner.services.forecast_store import ForecastStore
from planner.services.route_options import find_route_options

LOS_ANGELES, NEW_YORK = Coordinate(34.05, -118.24), Coordinate(40.71, -74.01)
LOAD_LB = 42_000


def main() -> int:
    # The hardest case allowed: the latest departure, a long trip and the closest checkpoints.
    departure = datetime.now(UTC) + timedelta(days=7)
    headers = {"User-Agent": "truck-route-weather/0.1"}
    with (
        httpx.Client(
            base_url="https://router.project-osrm.org", headers=headers, timeout=20
        ) as roads,
        httpx.Client(base_url="https://api.open-meteo.com", headers=headers, timeout=20) as sky,
    ):
        options = find_route_options(
            LOS_ANGELES, NEW_YORK, departure, OsrmClient(roads, RateLimiter(1.0)), load_map_data()
        )
        placed = [(option, place_checkpoints(option.route, departure, 10)) for option in options]
        places = [checkpoint.position for _, checkpoints in placed for checkpoint in checkpoints]
        grid = grid_for(places)
        cells = {grid.cell(place) for place in places}
        store = ForecastStore(OpenMeteoClient(sky))

        started = time.monotonic()
        forecasts = store.get(cells)
        first = time.monotonic() - started
        started = time.monotonic()
        store.get(cells)
        second = time.monotonic() - started

    print(f"{len(places)} checkpoints share {len(cells)} cells of {grid.degrees} degrees.")
    print(f"First fetch {first:.1f} s, second {second * 1000:.1f} ms.")
    routes = []
    for option, checkpoints in placed:
        stretches = []
        for checkpoint in checkpoints:
            arrival = forecasts.by_cell[grid.cell(checkpoint.position)].at(checkpoint.eta)
            stretches.append((checkpoint.represents_miles, assess(arrival.scored, LOAD_LB).level))
        routes.append(
            ScoredRoute(option.name, option.name, option.route.seconds, summarize(stretches))
        )
    ranked = rank(routes)
    for route in ranked:
        miles = {level.name: round(total) for level, total in route.risk.miles_by_level.items()}
        print(f"  {route.name}: {miles}, unknown {route.risk.unknown_miles:.0f}")
    print(*recommend(ranked).reasons, sep="\n")

    passed = len(cells) <= MAX_CELLS and not any(route.risk.unknown_miles for route in routes)
    print("Passed." if passed else "Failed: too many cells, or some weather is missing.")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
