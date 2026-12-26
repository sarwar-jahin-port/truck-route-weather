"""Distances and positions on the ground, in miles."""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise

EARTH_RADIUS_MILES = 3958.8
MILES_PER_DEGREE_LATITUDE = 69.0
SIMPLIFY_POINTS_AT_ONCE = 256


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


def points_every(
    line: Sequence[Coordinate], segment_miles: Iterable[float], step_miles: float
) -> list[Coordinate]:
    """Evenly spaced points along a line, starting at its first point."""
    points: list[Coordinate] = []
    travelled = 0.0
    for (start, end), length in zip(pairwise(line), segment_miles, strict=True):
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
    # Working in pieces is faster, and only adds the few points where they meet.
    ends = [*range(0, len(line) - 1, SIMPLIFY_POINTS_AT_ONCE), len(line) - 1]
    keep = set(ends)
    spans = list(pairwise(ends))
    while spans:
        start, end = spans.pop()
        ax, ay = places[start]
        x, y = places[end][0] - ax, places[end][1] - ay
        length = x * x + y * y
        furthest, furthest_index = limit, None
        for index in range(start + 1, end):
            dx, dy = places[index][0] - ax, places[index][1] - ay
            along = dx * x + dy * y
            if 0 < along < length:
                across = dx * y - dy * x
                off = across * across / length
            else:  # Beyond one of the ends, so measure from that end.
                if along > 0:
                    dx, dy = dx - x, dy - y
                off = dx * dx + dy * dy
            if off > furthest:
                furthest, furthest_index = off, index
        if furthest_index is not None:
            keep.add(furthest_index)
            spans += [(start, furthest_index), (furthest_index, end)]
    return [line[index] for index in sorted(keep)]


class NearbyPoints:
    """Tells whether any stored point is within a fixed radius, without checking all of them."""

    def __init__(self, radius_miles: float, points: Iterable[Coordinate] = ()) -> None:
        self._radius = radius_miles
        # Points by row, then by column, so that an empty row costs one look.
        self._rows: dict[int, dict[int, list[Coordinate]]] = {}
        for point in points:
            self.add(point)

    def add(self, point: Coordinate) -> None:
        row, column = self._cell(point)
        self._rows.setdefault(row, {}).setdefault(column, []).append(point)

    def has_near(self, point: Coordinate) -> bool:
        row, column = self._cell(point)
        # A mile covers more longitude further north, so look wide enough for this latitude.
        reach = math.ceil(1 / max(math.cos(math.radians(point.lat)), 0.1)) + 1
        for r in (row - 1, row, row + 1):
            if columns := self._rows.get(r):
                for c in range(column - reach, column + reach + 1):
                    for stored in columns.get(c, ()):
                        if distance_miles(point, stored) <= self._radius:
                            return True
        return False

    def _cell(self, point: Coordinate) -> tuple[int, int]:
        size = self._radius / MILES_PER_DEGREE_LATITUDE
        return math.floor(point.lat / size), math.floor(point.lon / size)
