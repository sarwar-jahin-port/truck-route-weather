"""How dangerous the weather is for a loaded truck at one place and time.

Every threshold and load limit in the product is defined here and nowhere else.
"""

import math
from bisect import bisect_right
from dataclasses import dataclass
from enum import IntEnum, StrEnum


class RiskLevel(IntEnum):
    """The value is the score used for average risk."""

    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


class Cause(StrEnum):
    WIND = "wind"
    RAIN = "rain"
    SNOW = "snow"
    LOAD = "load"


@dataclass(frozen=True, slots=True)
class Thresholds:
    """Where each level starts. A value exactly on a limit takes the higher level."""

    moderate: float
    high: float
    severe: float
    no_travel: float
    no_travel_at_limit: bool
    """Whether the No Travel limit itself is No Travel, or only values above it."""

    def level(self, value: float) -> RiskLevel:
        if value > self.no_travel or (self.no_travel_at_limit and value == self.no_travel):
            return RiskLevel.NO_TRAVEL
        return RiskLevel(bisect_right((self.moderate, self.high, self.severe), value))


WIND_MPH = Thresholds(25, 35, 45, 55, no_travel_at_limit=True)
RAIN_INCHES_PER_HOUR = Thresholds(0.10, 0.25, 0.50, 1.00, no_travel_at_limit=False)
SNOW_INCHES_PER_HOUR = Thresholds(0.5, 1.0, 2.0, 3.0, no_travel_at_limit=False)


@dataclass(frozen=True, slots=True)
class LoadRule:
    """In at least this much wind, a load above the limit raises the level."""

    min_wind_mph: float
    over_lb: float
    level: RiskLevel


# Wind of 55 mph or more is No Travel for any load, which the wind limits already cover.
LOAD_RULES = (
    LoadRule(min_wind_mph=45, over_lb=30_000, level=RiskLevel.NO_TRAVEL),
    LoadRule(min_wind_mph=35, over_lb=40_000, level=RiskLevel.SEVERE),
)


@dataclass(frozen=True, slots=True)
class Weather:
    """Conditions when the truck arrives. None means the forecast has no value."""

    wind_mph: float | None
    rain_inches_per_hour: float | None
    snow_inches_per_hour: float | None

    def __post_init__(self) -> None:
        for value in (self.wind_mph, self.rain_inches_per_hour, self.snow_inches_per_hour):
            # NaN is below no limit and above none, so it would pass as Low.
            if value is not None and not (math.isfinite(value) and value >= 0):
                raise ValueError(f"{value} is not a usable weather value.")


@dataclass(frozen=True, slots=True)
class Risk:
    level: RiskLevel | None
    """None means Unknown."""
    causes: tuple[Cause, ...] = ()
    """What produced the level. Empty when it is Low or Unknown."""


def assess(weather: Weather, load_lb: float) -> Risk:
    """The highest of the wind, rain, snow and load levels."""
    if not (math.isfinite(load_lb) and load_lb >= 0):
        raise ValueError(f"{load_lb} is not a usable load weight.")

    levels: dict[Cause, RiskLevel] = {}
    if weather.wind_mph is not None:
        wind = WIND_MPH.level(weather.wind_mph)
        load = _load_level(weather.wind_mph, load_lb)
        levels[Cause.WIND] = wind
        if load > wind:
            levels[Cause.LOAD] = load
    if weather.rain_inches_per_hour is not None:
        levels[Cause.RAIN] = RAIN_INCHES_PER_HOUR.level(weather.rain_inches_per_hour)
    if weather.snow_inches_per_hour is not None:
        levels[Cause.SNOW] = SNOW_INCHES_PER_HOUR.level(weather.snow_inches_per_hour)

    highest = max(levels.values(), default=RiskLevel.LOW)
    is_complete = {Cause.WIND, Cause.RAIN, Cause.SNOW} <= levels.keys()
    if not is_complete and highest < RiskLevel.NO_TRAVEL:
        return Risk(level=None)
    if highest == RiskLevel.LOW:
        return Risk(level=highest)
    return Risk(highest, tuple(cause for cause in Cause if levels.get(cause) == highest))


def _load_level(wind_mph: float, load_lb: float) -> RiskLevel:
    return max(
        (
            rule.level
            for rule in LOAD_RULES
            if wind_mph >= rule.min_wind_mph and load_lb > rule.over_lb
        ),
        default=RiskLevel.LOW,
    )
