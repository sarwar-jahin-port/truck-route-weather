from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest

from planner.services.forecast_store import ForecastStore
from planner.services.trip_planner import TripPlanner
from tests.fakes import DESTINATION, MAP_DATA, ORIGIN, FakeRouting, FakeWeather


@pytest.fixture
def routing() -> FakeRouting:
    return FakeRouting()


@pytest.fixture
def weather() -> FakeWeather:
    return FakeWeather()


@pytest.fixture(autouse=True)
def planner(
    monkeypatch: pytest.MonkeyPatch, routing: FakeRouting, weather: FakeWeather
) -> TripPlanner:
    planner = TripPlanner(routing, ForecastStore(weather), MAP_DATA)
    monkeypatch.setattr("planner.api.views.trip_planner", lambda: planner)
    return planner


@pytest.fixture
def trip() -> dict[str, Any]:
    tomorrow = datetime.now(UTC).astimezone(ZoneInfo("America/Chicago")) + timedelta(days=1)
    return {
        "origin": {"name": "Start", "lat": ORIGIN.lat, "lon": ORIGIN.lon},
        "destination": {"name": "End", "lat": DESTINATION.lat, "lon": DESTINATION.lon},
        "departure_local": f"{tomorrow:%Y-%m-%d}T06:00",
        "load_weight_lb": 40_000,
        "checkpoint_interval_miles": 25,
    }
