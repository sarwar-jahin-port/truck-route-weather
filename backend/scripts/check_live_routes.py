"""Try real trips against the live routing service. Run by hand; automated tests never do this.

uv run python -m scripts.check_live_routes [us | world]
"""

import sys
import time
from datetime import UTC, datetime
from itertools import combinations

import httpx

from planner.domain.checkpoints import CHECKPOINT_INTERVALS_MILES, place_checkpoints
from planner.domain.geo import Coordinate
from planner.domain.routes import overlap
from planner.providers.errors import ProviderError
from planner.providers.map_data import load_map_data
from planner.providers.rate_limit import RateLimiter
from planner.providers.routing import OsrmClient
from planner.services.route_options import NotEnoughRoutes, find_route_options

TRIPS = {
    "us": {
        "Chicago - Boston": (Coordinate(41.88, -87.63), Coordinate(42.36, -71.06)),
        "Chicago - Wilmington": (Coordinate(41.88, -87.63), Coordinate(39.74, -75.55)),
        "Chicago - Buffalo": (Coordinate(41.88, -87.63), Coordinate(42.89, -78.88)),
        "Wilmington - Boston": (Coordinate(39.74, -75.55), Coordinate(42.36, -71.06)),
        "Wilmington - Pittsburgh": (Coordinate(39.74, -75.55), Coordinate(40.44, -80.00)),
        "Baltimore - Philadelphia": (Coordinate(39.29, -76.61), Coordinate(39.95, -75.17)),
        "Dallas - Fort Worth": (Coordinate(32.78, -96.80), Coordinate(32.75, -97.33)),
        "Denver - Chicago": (Coordinate(39.74, -104.99), Coordinate(41.88, -87.63)),
        "Kansas City - Denver": (Coordinate(39.10, -94.58), Coordinate(39.74, -104.99)),
        "Las Vegas - Albuquerque": (Coordinate(36.17, -115.14), Coordinate(35.08, -106.65)),
        "Minneapolis - Seattle": (Coordinate(44.98, -93.27), Coordinate(47.61, -122.33)),
        "San Francisco - Salt Lake City": (Coordinate(37.77, -122.42), Coordinate(40.76, -111.89)),
        "Miami - Seattle": (Coordinate(25.76, -80.19), Coordinate(47.61, -122.33)),
    },
    "world": {
        "Toronto - Montreal": (Coordinate(43.65, -79.38), Coordinate(45.50, -73.57)),
        "London - Edinburgh": (Coordinate(51.51, -0.13), Coordinate(55.95, -3.19)),
        "Berlin - Munich": (Coordinate(52.52, 13.40), Coordinate(48.14, 11.58)),
        "Dhaka - Chattogram": (Coordinate(23.81, 90.41), Coordinate(22.36, 91.78)),
        "Delhi - Mumbai": (Coordinate(28.61, 77.21), Coordinate(19.08, 72.88)),
        "Sao Paulo - Rio de Janeiro": (Coordinate(-23.55, -46.63), Coordinate(-22.91, -43.17)),
        "Sydney - Melbourne": (Coordinate(-33.87, 151.21), Coordinate(-37.81, 144.96)),
    },
}


def main(group: str) -> int:
    departure = datetime.now(UTC)
    failures = 0
    with httpx.Client(
        base_url="https://router.project-osrm.org",
        headers={"User-Agent": "truck-route-weather/0.1"},
        timeout=20,
    ) as http:
        client = OsrmClient(http, RateLimiter(1.0))
        for trip, (origin, destination) in TRIPS[group].items():
            started = time.monotonic()
            try:
                options = find_route_options(
                    origin, destination, departure, client, load_map_data()
                )
            except (ProviderError, NotEnoughRoutes) as error:
                failures += 1
                print(f"FAIL {trip}: {error}")
                continue
            took = time.monotonic() - started
            routes = [option.route for option in options]
            shared = max(overlap(a, b) for a, b in combinations(routes, 2))
            print(f"OK   {trip}: {took:.1f}s, most shared road {shared:.0%}")
            for option in options:
                route = option.route
                for interval in CHECKPOINT_INTERVALS_MILES:
                    checkpoints = place_checkpoints(route, departure, interval)
                    covered = sum(checkpoint.represents_miles for checkpoint in checkpoints)
                    if abs(covered - route.miles) > 0.001:
                        failures += 1
                        print(f"FAIL checkpoints cover {covered} of {route.miles} miles")
                hours = route.seconds / 3600
                note = " (long detour)" if option.is_long_detour else ""
                print(f"       {option.name}: {route.miles:.0f} mi, {hours:.1f} h{note}")
    print("All trips passed." if not failures else f"{failures} failed.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "us"))
