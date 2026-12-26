"""Distances and positions on the ground, in miles."""

import math
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from itertools import pairwise

EARTH_RADIUS_MILES = 3958.8
MILES_PER_DEGREE_LATITUDE = 69.0


@dataclass(frozen=True, slots=True)
class Coordinate:
    lat: float
    lon: float


def distance_miles(a: Coordinate, b: Coordinate) -> float:
    """Great-circle distance."""
    lat_a, lat_b = math.radians(a.lat), math.radians(b.lat)
    half_lat = (lat_b - lat_a) / 2
    half_lon = math.radians(b.lon - a.lon) / 2
    h = math.sin(half_lat) ** 2 + math.cos(lat_a) * math.cos(lat_b) * math.sin(half_lon) ** 2
    return 2 * EARTH_RADIUS_MILES * math.asin(math.sqrt(h))


def interpolate(a: Coordinate, b: Coordinate, fraction: float) -> Coordinate:
    return Coordinate(a.lat + (b.lat - a.lat) * fraction, a.lon + (b.lon - a.lon) * fraction)


def points_beside(a: Coordinate, b: Coordinate, shares: Iterable[float]) -> list[Coordinate]:
    """Points level with the middle of a-b, moved sideways by shares of its length."""
    middle = interpolate(a, b, 0.5)
    shrink = max(math.cos(math.radians(middle.lat)), 0.1)
    north, east = b.lat - a.lat, (b.lon - a.lon) * shrink
    return [
        Coordinate(middle.lat + east * share, middle.lon - north * share / shrink)
        for share in shares
    ]


def points_around(place: Coordinate, radius_miles: float) -> list[Coordinate]:
    """Eight points on a circle around a place."""
    reach = radius_miles / MILES_PER_DEGREE_LATITUDE
    shrink = max(math.cos(math.radians(place.lat)), 0.1)
    angles = [step * math.pi / 4 for step in range(8)]
    return [
        Coordinate(place.lat + reach * math.sin(a), place.lon + reach * math.cos(a) / shrink)
        for a in angles
    ]


def points_every(line: Sequence[Coordinate], step_miles: float) -> list[Coordinate]:
    """Evenly spaced points along a line, starting at its first point."""
    points: list[Coordinate] = []
    travelled = 0.0
    for start, end in pairwise(line):
        length = distance_miles(start, end)
        while length > 0 and len(points) * step_miles <= travelled + length:
            fraction = (len(points) * step_miles - travelled) / length
            points.append(interpolate(start, end, fraction))
        travelled += length
    return points


def simplify(line: Sequence[Coordinate], tolerance_degrees: float) -> list[Coordinate]:
    """Drop points that lie almost on a straight line between others (Douglas-Peucker)."""
    # Plain numbers in one loop, because a long route has over 30,000 points.
    places = [(point.lon, point.lat) for point in line]
    limit = tolerance_degrees**2
    keep = {0, len(line) - 1}
    spans = [(0, len(line) - 1)]
    while spans:
        start, end = spans.pop()
        ax, ay = places[start]
        x, y = places[end][0] - ax, places[end][1] - ay
        length = x * x + y * y
        furthest, furthest_index = limit, None
        for index in range(start + 1, end):
            dx, dy = places[index][0] - ax, places[index][1] - ay
            if length:
                along = min(max((dx * x + dy * y) / length, 0.0), 1.0)
                dx, dy = dx - along * x, dy - along * y
            off = dx * dx + dy * dy
            if off > furthest:
                furthest, furthest_index = off, index
        if furthest_index is not None:
            keep.add(furthest_index)
            spans += [(start, furthest_index), (furthest_index, end)]
    return [line[index] for index in sorted(keep)]


class NearbyPoints:
    """Finds stored points within a fixed radius without checking all of them."""

    def __init__(self, radius_miles: float, points: Iterable[Coordinate] = ()) -> None:
        self._radius = radius_miles
        self._cells: dict[tuple[int, int], list[tuple[int, Coordinate]]] = {}
        self._count = 0
        for point in points:
            self.add(point)

    def add(self, point: Coordinate) -> None:
        self._cells.setdefault(self._cell(point), []).append((self._count, point))
        self._count += 1

    def near(self, point: Coordinate) -> Iterator[int]:
        """Yield the insertion order of each stored point within the radius."""
        row, column = self._cell(point)
        # A mile covers more longitude further north, so look wide enough for this latitude.
        reach = math.ceil(1 / max(math.cos(math.radians(point.lat)), 0.1)) + 1
        for r in range(row - 1, row + 2):
            for c in range(column - reach, column + reach + 1):
                for order, stored in self._cells.get((r, c), ()):
                    if distance_miles(point, stored) <= self._radius:
                        yield order

    def has_near(self, point: Coordinate) -> bool:
        return next(self.near(point), None) is not None

    def _cell(self, point: Coordinate) -> tuple[int, int]:
        size = self._radius / MILES_PER_DEGREE_LATITUDE
        return math.floor(point.lat / size), math.floor(point.lon / size)
