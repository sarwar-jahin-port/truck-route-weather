"""Weather and risk around the routes, hour by hour after departure."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta

from planner.domain.forecast import ArrivalWeather, Forecast
from planner.domain.geo import Coordinate
from planner.domain.risk import Risk, assess

HOURS_SHOWN = 48


@dataclass(frozen=True, slots=True)
class HeatmapHour:
    time: datetime
    weather: tuple[ArrivalWeather, ...]
    """One for each cell, in the order of the cells."""
    risk: tuple[Risk, ...]


def heatmap_hours(
    cells: Sequence[Coordinate],
    forecasts: Mapping[Coordinate, Forecast],
    departure: datetime,
    load_lb: float,
) -> list[HeatmapHour]:
    """The departure and each of the next 48 hours, using the same rules as the checkpoints."""
    hours = []
    for hour in range(HOURS_SHOWN + 1):
        time = departure + timedelta(hours=hour)
        weather = tuple(forecasts[cell].at(time) for cell in cells)
        risk = tuple(assess(arrival.scored, load_lb) for arrival in weather)
        hours.append(HeatmapHour(time, weather, risk))
    return hours
