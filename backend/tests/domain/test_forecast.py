from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from planner.domain.forecast import Forecast

START = datetime(2026, 12, 27, tzinfo=UTC)

# Each value is its own hour, so a test shows which hour was used.
HOURS = tuple(float(hour) for hour in range(48))
FORECAST = Forecast(
    START, wind_mph=HOURS, gust_mph=HOURS, wind_from_degrees=HOURS, rain_inches=HOURS,
    snow_inches=HOURS,
)  # fmt: skip


@pytest.mark.parametrize(
    ("time", "wind_hour", "rain_hour"),
    [
        ("14:00", 14, 14),
        ("14:00:01", 14, 15),
        ("14:20", 14, 15),
        ("14:29:59", 14, 15),
        ("14:30", 15, 15),  # A tie uses the later hour.
        ("14:59", 15, 15),
        ("15:00", 15, 15),
        ("00:00", 0, 0),
    ],
)
def test_wind_uses_the_nearest_hour_and_rain_the_hour_containing_it(
    time: str, wind_hour: int, rain_hour: int
) -> None:
    arrival = FORECAST.at(datetime.fromisoformat(f"2026-12-27T{time}+00:00"))

    assert arrival.scored.wind_mph == wind_hour
    assert arrival.gust_mph == wind_hour
    assert arrival.wind_from_degrees == wind_hour
    assert arrival.scored.rain_inches_per_hour == rain_hour
    assert arrival.scored.snow_inches_per_hour == rain_hour


def test_the_time_zone_of_the_arrival_does_not_matter() -> None:
    chicago = datetime(2026, 12, 27, 8, 20, tzinfo=ZoneInfo("America/Chicago"))

    assert FORECAST.at(chicago) == FORECAST.at(datetime(2026, 12, 27, 14, 20, tzinfo=UTC))


def test_a_repeated_hour_in_autumn_is_two_different_hours() -> None:
    chicago = ZoneInfo("America/Chicago")
    night = Forecast(datetime(2026, 11, 1, tzinfo=UTC), HOURS, HOURS, HOURS, HOURS, HOURS)
    first = datetime(2026, 11, 1, 1, 0, tzinfo=chicago)

    assert night.at(first).scored.wind_mph == 6
    assert night.at(first.replace(fold=1)).scored.wind_mph == 7


@pytest.mark.parametrize("moment", [START - timedelta(hours=1), START + timedelta(hours=48)])
def test_outside_the_forecast_is_missing(moment: datetime) -> None:
    arrival = FORECAST.at(moment)

    assert arrival.scored.wind_mph is None
    assert arrival.scored.rain_inches_per_hour is None
