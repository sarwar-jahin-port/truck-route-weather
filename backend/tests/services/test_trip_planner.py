from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from threading import Event

import pytest

from planner.domain.closures import WinterClosure
from planner.domain.geo import Coordinate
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
    assert routing.searches == 1


def test_every_departure_gives_the_same_result_as_planning_it(
    planner: TripPlanner, weather: FakeWeather
) -> None:
    # A storm that moves east, so that each hour and each route meet different weather.
    weather.extra_wind = lambda place, hour: max(0, 55 - 4 * abs(hour - 12 - 6 * (place.lon + 100)))
    hours = [TRIP.departure + timedelta(hours=hour) for hour in range(49)]

    departures = planner.plan(replace(TRIP, later_departures=tuple(hours[1:]))).departures

    assert [departure.time for departure in departures] == hours
    for departure in departures:
        best = planner.plan(replace(TRIP, departure=departure.time)).routes[0]
        assert departure.route == best.scored
        assert departure.arrival == best.checkpoints[-1].checkpoint.eta
    assert len({tuple(d.route.risk.miles_by_level.values()) for d in departures}) > 10


@pytest.mark.parametrize(
    ("place", "hours_left", "searches"),
    [
        # The trip can take until the next day, so a road matters from the day before it closes.
        pytest.param(Coordinate(41, -98), 12, 2, id="on-the-way"),
        pytest.param(Coordinate(45, -120), 49, 1, id="far-away"),
    ],
)
def test_departures_are_left_out_only_if_a_road_nearby_closes(
    routing: FakeRouting, weather: FakeWeather, place: Coordinate, hours_left: int, searches: int
) -> None:
    noon = datetime(2026, 10, 20, 12, tzinfo=UTC)
    road = WinterClosure("Pass", place, closes=(10, 22), opens=(5, 20))
    planner = TripPlanner(routing, ForecastStore(weather), replace(MAP_DATA, closures=(road,)))
    later = tuple(noon + timedelta(hours=hour) for hour in range(1, 49))

    departures = planner.plan(replace(TRIP, departure=noon, later_departures=later)).departures
    planner.plan(replace(TRIP, departure=noon + timedelta(days=1)))

    assert len(departures) == hours_left
    assert routing.searches == searches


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
