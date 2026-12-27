"""Stand-ins for the outside services, for tests of everything above them."""

import threading
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta

from planner.domain.borders import Borders, Land
from planner.domain.forecast import Forecast
from planner.domain.geo import Coordinate
from planner.domain.routes import Route
from planner.providers.map_data import MapData
from tests.helpers import drive

# From near McCook, Nebraska (Central time) to near Omaha.
ORIGIN, DESTINATION = Coordinate(40, -100), Coordinate(40, -96)
FAST = drive((40, -100), (40, -96))
NORTHERN = drive((40, -100), (41, -98), (40, -96))
SOUTHERN = drive((40, -100), (38.8, -98), (40, -96))

_CORNERS = [(30, -110), (50, -110), (50, -90), (30, -90), (30, -110)]
MAP_DATA = MapData((), Borders([Land("USA", [Coordinate(lat, lon) for lat, lon in _CORNERS])]), ())


class FakeRouting:
    def __init__(self) -> None:
        self.routes = [FAST, NORTHERN, SOUTHERN]
        self.error: Exception | None = None
        self.searches = 0
        self.wait_for: threading.Event | None = None

    def alternatives(self, origin: Coordinate, destination: Coordinate) -> list[Route]:
        self.searches += 1
        if self.wait_for:
            self.wait_for.wait(timeout=5)
        if self.error:
            raise self.error
        return self.routes

    def routes_via(
        self, origin: Coordinate, vias: Sequence[Coordinate], destination: Coordinate
    ) -> list[Route]:
        return [FAST for _ in vias]

    def seconds_via(
        self, origin: Coordinate, vias: Sequence[Coordinate], destination: Coordinate
    ) -> list[float | None]:
        return [FAST.seconds for _ in vias]


class FakeWeather:
    """Wind chosen by place, plus extra wind in some hours if a test needs that."""

    def __init__(self) -> None:
        self.wind_at: Callable[[Coordinate], float | None] = lambda place: 10.0
        self.extra_wind: Callable[[Coordinate, int], float] = lambda place, hour: 0.0
        self.error: Exception | None = None
        self.asked: list[Coordinate] = []

    def forecasts(self, places: Sequence[Coordinate]) -> list[Forecast]:
        self.asked += places
        if self.error:
            raise self.error
        start = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) - timedelta(hours=2)
        hours = 24 * 14
        return [
            Forecast(
                start,
                wind_mph=self._wind(place, hours),
                gust_mph=(20.0,) * hours,
                wind_from_degrees=(270.0,) * hours,
                rain_inches=(0.0,) * hours,
                snow_inches=(0.0,) * hours,
            )
            for place in places
        ]

    def _wind(self, place: Coordinate, hours: int) -> tuple[float | None, ...]:
        wind = self.wind_at(place)
        if wind is None:
            return (None,) * hours
        return tuple(wind + self.extra_wind(place, hour) for hour in range(hours))
