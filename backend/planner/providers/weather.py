"""Hourly forecasts from Open-Meteo."""

import math
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Any, cast

import httpx
import orjson

from planner.domain.forecast import Forecast, Values
from planner.domain.geo import Coordinate
from planner.providers.errors import WeatherRateLimited, WeatherUnavailable
from planner.providers.retry import get_with_retry

# A departure up to 7 days ahead, plus up to 7 days of driving. More would cost extra per place.
FORECAST_DAYS = 14

# Checked in every answer, because a changed unit would silently change the risk.
EXPECTED_UNITS = {
    "time": "unixtime",
    "wind_speed_10m": "mp/h",
    "wind_gusts_10m": "mp/h",
    "wind_direction_10m": "°",
    "rain": "inch",
    "showers": "inch",
    "snowfall": "inch",
}

DEFAULT_PAUSE_SECONDS = 60.0

# A daily limit can take hours to reset. It applies to the server's address, and a host can use
# several, so it is worth trying again sooner.
MAX_PAUSE_SECONDS = 300.0


class OpenMeteoClient:
    def __init__(self, http: httpx.Client, now: Callable[[], float] = time.time) -> None:
        self._http = http
        self._now = now
        self._paused_until = 0.0

    def forecasts(self, places: Sequence[Coordinate]) -> list[Forecast]:
        """One forecast for each place, in the same order."""
        params = {
            "latitude": ",".join(f"{place.lat:.4f}" for place in places),
            "longitude": ",".join(f"{place.lon:.4f}" for place in places),
            "hourly": ",".join(name for name in EXPECTED_UNITS if name != "time"),
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "timeformat": "unixtime",
            "forecast_days": str(FORECAST_DAYS),
        }
        try:
            response = get_with_retry(self._http, "/v1/forecast", params, self._check_pause)
        except httpx.TransportError as error:
            raise WeatherUnavailable("The weather service did not respond.") from error
        if response.status_code == 429:
            self._paused_until = self._now() + _pause_seconds(response, self._now())
            self._check_pause()
        if response.status_code != 200:
            raise WeatherUnavailable(
                f"The weather service answered with status {response.status_code}."
            )
        try:
            body = orjson.loads(response.content)  # Several times faster than response.json().
            # One place gives an object, several give a list.
            forecasts = [_parse(raw) for raw in (body if isinstance(body, list) else [body])]
        except (ValueError, KeyError, TypeError, IndexError) as error:
            raise WeatherUnavailable("The weather service sent an unreadable forecast.") from error
        if len(forecasts) != len(places):
            raise WeatherUnavailable("The weather service left out some places.")
        return forecasts

    def _check_pause(self) -> None:
        """Refuse without calling while the service is refusing us."""
        remaining = self._paused_until - self._now()
        if remaining > 0:
            raise WeatherRateLimited(remaining)


def _pause_seconds(response: httpx.Response, now: float) -> float:
    try:
        pause = float(response.headers["x-ratelimit-reset"]) - now
    except KeyError, ValueError:
        return DEFAULT_PAUSE_SECONDS
    return min(max(pause, 1.0), MAX_PAUSE_SECONDS) if math.isfinite(pause) else MAX_PAUSE_SECONDS


def _parse(raw: dict[str, Any]) -> Forecast:
    hourly, units = raw["hourly"], raw["hourly_units"]
    for name, unit in EXPECTED_UNITS.items():
        if units[name] != unit:
            raise ValueError(f"{name} is in {units[name]}, not {unit}.")

    times = hourly["time"]
    if times != list(range(times[0], times[0] + 3600 * len(times), 3600)):
        raise ValueError("The forecast hours are not in sequence.")

    def values(name: str) -> Values:
        found = _usable(hourly[name])
        if len(found) != len(times):
            raise ValueError(f"{name} does not have one value for each hour.")
        return found

    return Forecast(
        start=datetime.fromtimestamp(times[0], UTC),
        wind_mph=values("wind_speed_10m"),
        gust_mph=values("wind_gusts_10m"),
        wind_from_degrees=values("wind_direction_10m"),
        rain_inches=_total(values("rain"), values("showers")),
        snow_inches=values("snowfall"),
    )


def _usable(values: Sequence[float | None]) -> Values:
    """Impossible values become gaps, so they lead to Unknown and never to Low."""
    # Checking them all at once is much faster, and almost every forecast is complete.
    if None not in values:
        numbers = cast("Sequence[float]", values)
        if math.isfinite(sum(numbers)) and min(numbers) >= 0:
            return tuple(map(float, numbers))
    return tuple(
        float(value) if value is not None and math.isfinite(value) and value >= 0 else None
        for value in values
    )


def _total(rain: Values, showers: Values) -> Values:
    # Rounded because 0.01 + 0.09 is just below 0.10 in binary, which would miss a limit.
    return tuple(
        None if a is None or b is None else round(a + b, 4) if a or b else 0.0
        for a, b in zip(rain, showers, strict=True)
    )
