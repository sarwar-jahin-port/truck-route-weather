import time
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest

from planner.domain.forecast import Forecast
from planner.domain.geo import Coordinate
from planner.providers.errors import WeatherRateLimited, WeatherUnavailable
from planner.services import forecast_store
from planner.services.forecast_store import PLACES_PER_CALL, ForecastStore

START = datetime(2026, 12, 27, 6, tzinfo=UTC)
CELLS = [Coordinate(40, -100 + index / 10) for index in range(PLACES_PER_CALL + 20)]


class FakeWeather:
    def __init__(self) -> None:
        self.calls: list[tuple[Coordinate, ...]] = []
        self.failing: set[Coordinate] = set()
        self.error: WeatherUnavailable = WeatherUnavailable("down")
        self.wind = 10.0
        self.delay = 0.0

    def forecasts(self, places: Sequence[Coordinate]) -> list[Forecast]:
        self.calls.append(tuple(places))
        time.sleep(self.delay)
        if self.failing.intersection(places):
            raise self.error
        # The longitude is in the forecast, to show that each cell gets its own.
        return [
            Forecast(START, (self.wind,), (self.wind,), (place.lon,), (0.0,), (0.0,))
            for place in places
        ]


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def weather() -> FakeWeather:
    return FakeWeather()


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def store(weather: FakeWeather, clock: Clock) -> ForecastStore:
    return ForecastStore(weather, clock)


def test_large_requests_are_split_and_each_cell_gets_its_own_forecast(
    store: ForecastStore, weather: FakeWeather
) -> None:
    result = store.get(CELLS)

    assert sorted(len(call) for call in weather.calls) == [20, PLACES_PER_CALL]
    assert list(result.by_cell) == CELLS
    assert all(f.wind_from_degrees == (cell.lon,) for cell, f in result.by_cell.items())
    assert not result.is_stale


def test_only_cells_without_a_fresh_forecast_are_fetched(
    store: ForecastStore, weather: FakeWeather, clock: Clock
) -> None:
    store.get(CELLS[:2])
    clock.now += timedelta(hours=1)
    store.get([*CELLS[:3], CELLS[0]])

    assert weather.calls == [tuple(CELLS[:2]), (CELLS[2],)]


def test_an_old_forecast_is_replaced(
    store: ForecastStore, weather: FakeWeather, clock: Clock
) -> None:
    store.get(CELLS[:1])
    clock.now += timedelta(hours=1, seconds=1)
    weather.wind = 50
    result = store.get(CELLS[:1])

    assert result.by_cell[CELLS[0]].wind_mph == (50,)
    assert result.fetched_at == clock.now


def test_an_older_forecast_is_used_and_marked_when_the_service_fails(
    store: ForecastStore, weather: FakeWeather, clock: Clock
) -> None:
    store.get(CELLS[:1])
    clock.now += timedelta(hours=6)
    weather.failing = {CELLS[0]}
    result = store.get(CELLS[:1])

    assert result.is_stale
    assert result.fetched_at == START

    clock.now += timedelta(seconds=1)
    with pytest.raises(WeatherUnavailable):
        store.get(CELLS[:1])


def test_a_partial_failure_keeps_what_arrived(store: ForecastStore, weather: FakeWeather) -> None:
    weather.failing = {CELLS[-1]}
    weather.error = WeatherRateLimited(30)
    with pytest.raises(WeatherRateLimited):
        store.get(CELLS)

    weather.failing, weather.calls = set(), []
    store.get(CELLS)

    assert weather.calls == [tuple(CELLS[PLACES_PER_CALL:])]


def test_the_same_trip_planned_twice_at_once_is_fetched_once(
    store: ForecastStore, weather: FakeWeather
) -> None:
    weather.delay = 0.05
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(store.get, [CELLS[:5]] * 4))

    assert len(weather.calls) == 1
    assert all(len(result.by_cell) == 5 for result in results)


def test_the_oldest_forecasts_are_dropped_first(
    store: ForecastStore, weather: FakeWeather, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(forecast_store, "MAX_KEPT", 2)
    store.get(CELLS[:1])
    store.get(CELLS[1:3])
    weather.calls = []
    store.get(CELLS[1:3])
    assert weather.calls == []

    store.get(CELLS[:1])
    assert weather.calls == [(CELLS[0],)]


def test_an_empty_request_is_refused(store: ForecastStore) -> None:
    with pytest.raises(ValueError, match="At least one"):
        store.get([])
