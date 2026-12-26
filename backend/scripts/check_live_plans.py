"""Plan real trips through the API and check the whole answer.

Uses the live services, so it is not part of the automated tests.
Usage: uv run python -m scripts.check_live_plans http://127.0.0.1:8000
"""

import sys
import time
from collections.abc import Iterator
from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import httpx

TARGET_SECONDS = 6.0
CACHED_TARGET_SECONDS = 0.3
SECONDS_BETWEEN_TRIPS = 1.0

# The free weather service allows 600 places a minute, which is about three new trips.
TRIPS = [
    ("Miami", "Seattle"),
    ("Dallas", "Fort Worth"),
    ("Chicago", "Wilmington Delaware"),
]


def main(address: str) -> None:
    problems = 0
    with httpx.Client(base_url=address, timeout=120) as http:
        for start, end in TRIPS:
            origin, destination = (_find(http, text) for text in (start, end))
            leaving = datetime.now(ZoneInfo(origin["time_zone"])) + timedelta(hours=6)
            trip = {
                "origin": {key: origin[key] for key in ("name", "lat", "lon")},
                "destination": {key: destination[key] for key in ("name", "lat", "lon")},
                "departure_local": f"{leaving:%Y-%m-%dT%H:%M}",
                "load_weight_lb": 42_000,
            }
            plan, seconds, size = _plan(http, trip)
            _, again, _ = _plan(http, trip)
            found = [*_problems(plan), *_departure_problems(http, trip, plan)]
            if seconds > TARGET_SECONDS:
                found.append(f"took over {TARGET_SECONDS:.0f} s")
            if again > CACHED_TARGET_SECONDS:
                found.append(f"cached took over {CACHED_TARGET_SECONDS * 1000:.0f} ms")
            problems += bool(found)
            print(
                f"{'BAD ' if found else 'OK  '} {origin['name']} - {destination['name']}: "
                f"{seconds:.1f} s, cached {again * 1000:.0f} ms, {size / 1000:.0f} KB {found or ''}"
            )
            for route in plan["routes"]:
                miles = {level: m for level, m in route["miles_by_level"].items() if m}
                print(f"       {route['rank']}. {route['name']}: {miles}")
            choice = plan["recommendation"]
            print(f"       Recommended: {choice['route_id']}. {' '.join(choice['reasons'])}")
            for name in ("first_without_severe", "lowest_risk"):
                index = plan["departures"][name]
                print(f"       {name}: {_describe(plan, index)}")
            time.sleep(SECONDS_BETWEEN_TRIPS)
    sys.exit(f"{problems} trips have problems." if problems else None)


def _find(http: httpx.Client, text: str) -> dict[str, Any]:
    response = http.get("/api/places", params={"q": text})
    response.raise_for_status()
    place: dict[str, Any] = response.json()["places"][0]
    return place


def _plan(http: httpx.Client, trip: dict[str, Any]) -> tuple[dict[str, Any], float, int]:
    started = time.monotonic()
    response = http.post("/api/trips/plan", json=trip)
    seconds = time.monotonic() - started
    if response.is_error:
        sys.exit(f"{response.status_code}: {response.text}")
    return response.json(), seconds, response.num_bytes_downloaded


def _departure_problems(
    http: httpx.Client, trip: dict[str, Any], plan: dict[str, Any]
) -> Iterator[str]:
    """Plan some of the other departures and compare. Routes and weather come from the cache."""
    options, advice = plan["departures"]["options"], plan["departures"]
    chosen = {0, 24, len(options) - 1, advice["lowest_risk"], advice["first_without_severe"] or 0}
    for index in sorted(chosen):
        option = options[index]
        direct, _, _ = _plan(http, {**trip, "departure_local": option["departure_local"]})
        best = direct["routes"][0]
        if (best["id"], best["arrival"], best["miles_by_level"]) != (
            option["route_id"], option["arrival"], option["miles_by_level"],
        ):  # fmt: skip
            yield f"departure {index} differs from planning it directly"


def _describe(plan: dict[str, Any], index: int | None) -> str:
    if index is None:
        return "none"
    option = plan["departures"]["options"][index]
    miles = {level: m for level, m in option["miles_by_level"].items() if m}
    return f"+{index} h, {option['departure_local']}, {option['route_id']}, {miles}"


def _problems(plan: dict[str, Any]) -> list[str]:
    found = []
    if len(plan["routes"]) != 3:
        found.append("not three routes")
    for route in plan["routes"]:
        etas = [datetime.fromisoformat(point["eta"]) for point in route["checkpoints"]]
        if etas != sorted(etas):
            found.append(f"{route['id']}: arrival times go backwards")
        if route["miles_by_level"]["unknown"]:
            found.append(f"{route['id']}: missing weather")
    if any(None in row for row in plan["heatmap"]["level"]):
        found.append("heatmap has gaps")
    return found


if __name__ == "__main__":
    main(*sys.argv[1:])
