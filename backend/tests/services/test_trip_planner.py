from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import Event

import pytest

from planner.domain.risk import RiskLevel
from planner.providers.errors import RoutingUnavailable
from planner.services.forecast_store import ForecastStore
from planner.services.trip_planner import TripPlanner, TripRequest
from tests.fakes import DESTINATION, FAST, MAP_DATA, ORIGIN, FakeRouting, FakeWeather

TRIP = TripRequest(
    ORIGIN, DESTINATION, datetime.now(UTC) + timedelta(hours=1), load_lb=40_000,
    checkpoint_interval_miles=25,
)  # fmt: skip


@pytest.fixture
def routing() -> FakeRouting:
    return FakeRouting()


@pytest.fixture
def weather() -> FakeWeather:
    return FakeWeather()


@pytest.fixture
def planner(routing: FakeRouting, weather: FakeWeather) -> TripPlanner:
    return TripPlanner(routing, ForecastStore(weather), MAP_DATA)


def test_calm_weather_recommends_the_fastest_route(planner: TripPlanner) -> None:
    plan = planner.plan(TRIP)

    assert len(plan.routes) == 3
    assert plan.routes[0].option.route == FAST
    assert plan.recommendation.route == plan.routes[0].scored
    assert not plan.weather_is_stale


def test_strong_wind_on_the_fastest_route_moves_it_down(
    planner: TripPlanner, weather: FakeWeather
) -> None:
    weather.wind_at = lambda place: 60.0 if 39.7 < place.lat < 40.3 and place.lon > -99 else 10.0

    plan = planner.plan(TRIP)

    assert plan.routes[-1].option.route == FAST
    # Every route ends at the same windy destination, so none is safe.
    assert plan.recommendation.route is None


def test_heatmap_covers_49_hours_from_departure_with_the_same_rules(
    planner: TripPlanner, weather: FakeWeather
) -> None:
    weather.wind_at = lambda place: 60.0 if place.lon > -98 else 10.0

    heatmap = planner.plan(TRIP).heatmap

    assert [hour.time for hour in heatmap.hours] == [
        TRIP.departure + timedelta(hours=hour) for hour in range(49)
    ]
    for cell, risk in zip(heatmap.cells, heatmap.hours[0].risk, strict=True):
        assert risk.level == (RiskLevel.NO_TRAVEL if cell.lon > -98 else RiskLevel.LOW)


def test_a_repeated_trip_uses_the_cache_even_with_another_load_and_hour(
    planner: TripPlanner, routing: FakeRouting, weather: FakeWeather
) -> None:
    morning = replace(TRIP, departure=(TRIP.departure + timedelta(days=1)).replace(hour=6))
    planner.plan(morning)
    asked = len(weather.asked)
    planner.plan(replace(morning, load_lb=5_000, departure=morning.departure.replace(hour=9)))
    assert routing.searches == 1
    assert len(weather.asked) == asked

    planner.plan(replace(morning, departure=morning.departure + timedelta(days=1)))
    assert routing.searches == 2


def test_the_same_trip_at_the_same_time_is_searched_once(
    planner: TripPlanner, routing: FakeRouting
) -> None:
    routing.wait_for = Event()
    with ThreadPoolExecutor(max_workers=3) as pool:
        plans = [pool.submit(planner.plan, TRIP) for _ in range(3)]
        routing.wait_for.set()

    assert all(len(plan.result().routes) == 3 for plan in plans)
    assert routing.searches == 1


def test_a_failed_search_is_not_remembered(planner: TripPlanner, routing: FakeRouting) -> None:
    routing.error = RoutingUnavailable("down")
    with pytest.raises(RoutingUnavailable):
        planner.plan(TRIP)

    routing.error = None
    assert planner.plan(TRIP).routes
