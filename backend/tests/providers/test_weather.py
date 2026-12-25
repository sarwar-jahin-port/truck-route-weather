import copy
import json
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from planner.domain.geo import Coordinate
from planner.providers.errors import WeatherRateLimited, WeatherUnavailable
from planner.providers.weather import OpenMeteoClient

RECORDINGS = Path(__file__).resolve().parent.parent / "recordings"
ONE = json.loads((RECORDINGS / "open_meteo_one_place.json").read_bytes())
TWO = json.loads((RECORDINGS / "open_meteo_two_places.json").read_bytes())
MONTREAL, CHICAGO = Coordinate(45.5, -73.6), Coordinate(41.9, -87.6)

NOW = 1_800_000_000.0

type Handler = Callable[[httpx.Request], httpx.Response]


def client(handler: Handler, now: Callable[[], float] = lambda: NOW) -> OpenMeteoClient:
    http = httpx.Client(base_url="https://weather.test", transport=httpx.MockTransport(handler))
    return OpenMeteoClient(http, now)


def answering(body: Any) -> OpenMeteoClient:
    return client(lambda _: httpx.Response(200, json=body))


def test_reads_a_real_response_for_several_places() -> None:
    forecasts = answering(TWO).forecasts([MONTREAL, CHICAGO])

    assert len(forecasts) == 2
    for forecast, raw in zip(forecasts, TWO, strict=True):
        hourly = raw["hourly"]
        assert forecast.start == datetime.fromtimestamp(hourly["time"][0], UTC)
        assert list(forecast.wind_mph) == hourly["wind_speed_10m"]
        assert list(forecast.gust_mph) == hourly["wind_gusts_10m"]
        assert list(forecast.wind_from_degrees) == hourly["wind_direction_10m"]
        assert list(forecast.snow_inches) == hourly["snowfall"]


def test_reads_a_real_response_for_one_place() -> None:
    [forecast] = answering(ONE).forecasts([CHICAGO])

    assert len(forecast.wind_mph) == 14 * 24


def test_the_request_asks_for_the_right_units_and_order() -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json=TWO)

    client(handler).forecasts([MONTREAL, CHICAGO])

    params = requests[0].url.params
    assert params["latitude"] == "45.5000,41.9000"
    assert params["longitude"] == "-73.6000,-87.6000"
    assert params["wind_speed_unit"] == "mph"
    assert params["precipitation_unit"] == "inch"


def test_rain_includes_showers_and_lands_exactly_on_a_limit() -> None:
    body = copy.deepcopy(ONE)
    body["hourly"]["rain"][0], body["hourly"]["showers"][0] = 0.01, 0.09

    [forecast] = answering(body).forecasts([CHICAGO])

    assert 0.01 + 0.09 < 0.10
    assert forecast.rain_inches[0] == 0.10


@pytest.mark.parametrize("gap", [None, -1.0])
@pytest.mark.parametrize("name", ["rain", "showers"])
def test_a_gap_in_rain_or_showers_makes_the_total_missing(name: str, gap: float | None) -> None:
    body = copy.deepcopy(ONE)
    body["hourly"][name][5] = gap

    [forecast] = answering(body).forecasts([CHICAGO])

    assert forecast.rain_inches[5] is None
    assert forecast.rain_inches[6] is not None


@pytest.mark.parametrize(
    ("name", "unit"), [("snowfall", "cm"), ("wind_speed_10m", "km/h"), ("rain", "mm")]
)
def test_a_changed_unit_is_refused(name: str, unit: str) -> None:
    body = copy.deepcopy(ONE)
    body["hourly_units"][name] = unit

    with pytest.raises(WeatherUnavailable, match="unreadable"):
        answering(body).forecasts([CHICAGO])


def test_missing_places_hours_or_fields_are_refused() -> None:
    short, skipped, without_snow = copy.deepcopy(ONE), copy.deepcopy(ONE), copy.deepcopy(ONE)
    short["hourly"]["rain"].pop()
    skipped["hourly"]["time"][3] += 3600
    del without_snow["hourly"]["snowfall"]

    bodies: list[Any] = [short, skipped, without_snow, [], {}, None]
    for body in bodies:
        with pytest.raises(WeatherUnavailable):
            answering(body).forecasts([CHICAGO])
    with pytest.raises(WeatherUnavailable, match="left out"):
        answering(ONE).forecasts([CHICAGO, MONTREAL])


@pytest.mark.parametrize(
    ("headers", "pause"),
    [
        ({"x-ratelimit-reset": str(NOW + 46)}, 46),
        ({"x-ratelimit-reset": str(NOW - 5)}, 1),
        ({"x-ratelimit-reset": str(NOW + 90_000)}, 3600),
        ({"x-ratelimit-reset": "soon"}, 60),
        ({}, 60),
    ],
)
def test_after_a_rate_limit_no_call_is_made_until_it_resets(
    headers: dict[str, str], pause: float
) -> None:
    time = NOW
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls == 1:
            return httpx.Response(429, headers=headers, json={"error": True})
        return httpx.Response(200, json=ONE)

    weather = client(handler, lambda: time)

    with pytest.raises(WeatherRateLimited) as refusal:
        weather.forecasts([CHICAGO])
    assert refusal.value.retry_after_seconds == pause

    time = NOW + pause - 0.5
    with pytest.raises(WeatherRateLimited):
        weather.forecasts([CHICAGO])
    assert calls == 1

    time = NOW + pause
    assert weather.forecasts([CHICAGO])


def test_a_temporary_failure_is_retried_once() -> None:
    answers = [httpx.Response(502), httpx.Response(200, json=ONE)]

    assert client(lambda _: answers.pop(0)).forecasts([CHICAGO])


def test_lasting_failures_are_reported() -> None:
    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow", request=request)

    handlers: list[Handler] = [
        slow,
        lambda _: httpx.Response(503),
        lambda _: httpx.Response(400, json={"error": True, "reason": "bad"}),
        lambda _: httpx.Response(200, text="<html>"),
    ]
    for handler in handlers:
        with pytest.raises(WeatherUnavailable):
            client(handler).forecasts([CHICAGO])
