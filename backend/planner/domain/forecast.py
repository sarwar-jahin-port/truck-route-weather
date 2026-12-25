"""An hourly forecast for one place, and the weather in it when the truck arrives."""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from planner.domain.risk import Weather

type Values = Sequence[float | None]


@dataclass(frozen=True, slots=True)
class ArrivalWeather:
    scored: Weather
    gust_mph: float | None
    """For information only. Risk uses the sustained wind."""
    wind_from_degrees: float | None


@dataclass(frozen=True, slots=True)
class Forecast:
    """One value for each hour, starting at `start`. None is a gap."""

    start: datetime
    wind_mph: Values
    gust_mph: Values
    wind_from_degrees: Values
    rain_inches: Values
    """Total for the hour that ends at each time. Includes showers."""
    snow_inches: Values
    """Total for the hour that ends at each time."""

    def at(self, moment: datetime) -> ArrivalWeather:
        hours = (moment - self.start).total_seconds() / 3600
        nearest = math.floor(hours + 0.5)
        # Rain and snow are labelled by the end of their hour, so 14:20 is in the 15:00 value.
        containing = math.ceil(hours)
        return ArrivalWeather(
            scored=Weather(
                wind_mph=_value(self.wind_mph, nearest),
                rain_inches_per_hour=_value(self.rain_inches, containing),
                snow_inches_per_hour=_value(self.snow_inches, containing),
            ),
            gust_mph=_value(self.gust_mph, nearest),
            wind_from_degrees=_value(self.wind_from_degrees, nearest),
        )


def _value(values: Values, index: int) -> float | None:
    return values[index] if 0 <= index < len(values) else None
