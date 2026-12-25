"""Finds routes that leave a country when the trip does not need to."""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from itertools import pairwise

from planner.domain.geo import Coordinate, distance_miles, points_around, points_every
from planner.domain.routes import Route

# The outlines are up to two miles off, and some highways run right beside a border. One in
# Bangladesh looks as if it spends 20 miles in India without ever leaving the country.
MIN_DEPTH_MILES = 2.5
MAX_MILES_ABROAD = 3.0

BANDS_PER_DEGREE = 10


@dataclass(frozen=True, eq=False)
class Land:
    """One unbroken piece of a country."""

    country: str
    outline: Sequence[Coordinate]
    # Outline sides grouped by latitude, so a check looks at a few of them instead of thousands.
    _sides: dict[int, list[tuple[Coordinate, Coordinate]]] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        for a, b in pairwise(self.outline):
            for band in range(_band(min(a.lat, b.lat)), _band(max(a.lat, b.lat)) + 1):
                self._sides.setdefault(band, []).append((a, b))

    def contains(self, place: Coordinate) -> bool:
        """Count the sides crossed when leaving the place eastwards. Odd means it is inside."""
        inside = False
        for a, b in self._sides.get(_band(place.lat), ()):
            if (a.lat > place.lat) != (b.lat > place.lat):
                crossing = a.lon + (place.lat - a.lat) / (b.lat - a.lat) * (b.lon - a.lon)
                inside ^= place.lon < crossing
        return inside


def _band(lat: float) -> int:
    return math.floor(lat * BANDS_PER_DEGREE)


class Borders:
    def __init__(self, lands: Iterable[Land]) -> None:
        self._lands = tuple(lands)

    def land_at(self, place: Coordinate) -> Land:
        """The land under a place, or the nearest one for places just off the coast."""
        for land in self._lands:
            if land.contains(place):
                return land
        return min(
            self._lands,
            key=lambda land: min(distance_miles(place, point) for point in land.outline),
        )

    def leaves(self, route: Route, country: str) -> bool:
        """Whether the route spends more than a few miles in other countries."""
        home = [land for land in self._lands if land.country == country]
        others = [land for land in self._lands if land.country != country]
        miles = 0.0
        for point in points_every(route.points, 1.0):
            if any(land.contains(point) for land in home):
                continue
            around = points_around(point, MIN_DEPTH_MILES)
            if any(land.contains(near) for near in around for land in home):
                continue
            if any(land.contains(point) for land in others):
                miles += 1.0
                if miles > MAX_MILES_ABROAD:
                    return True
        return False
