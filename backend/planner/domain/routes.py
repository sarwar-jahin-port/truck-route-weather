"""Routes, and the rules for telling them apart."""

from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property

from planner.domain.geo import Coordinate, NearbyPoints, points_every, simplify

# Points this close are on the same road, including the two sides of a divided highway.
SAME_ROAD_MILES = 1.0

# About 60 feet, which cannot be seen until the map is zoomed far in.
DRAWING_TOLERANCE_DEGREES = 0.0002

# Points this close, but at least this far apart along the route, mean the truck came back.
REPEATED_ROAD_MILES = 0.12
REPEATED_AFTER_MILES = 3.0
REPEATED_STEP_MILES = 0.2  # Under twice the distance above, so no return trip falls between points.


@dataclass(frozen=True)
class Route:
    """A drivable path. Segment i joins points i and i + 1."""

    points: tuple[Coordinate, ...]
    segment_miles: tuple[float, ...]
    segment_seconds: tuple[float, ...]

    def __post_init__(self) -> None:
        if not (len(self.segment_miles) == len(self.segment_seconds) == len(self.points) - 1 > 0):
            raise ValueError("A route needs one distance and one time for each segment.")

    @cached_property
    def miles(self) -> float:
        return sum(self.segment_miles)

    @cached_property
    def seconds(self) -> float:
        return sum(self.segment_seconds)

    def points_every(self, step_miles: float) -> list[Coordinate]:
        return points_every(self.points, self.segment_miles, step_miles)

    # Kept because it is used many times, and a long route has over 30,000 points.
    @cached_property
    def half_mile_points(self) -> tuple[Coordinate, ...]:
        """A point at every half mile."""
        return tuple(self.points_every(0.5))

    @cached_property
    def mile_points(self) -> tuple[Coordinate, ...]:
        """A point at every mile."""
        return self.half_mile_points[::2]

    @cached_property
    def drawing(self) -> tuple[Coordinate, ...]:
        """The same line with fewer points, for showing on a map."""
        return tuple(simplify(self.points, DRAWING_TOLERANCE_DEGREES))

    @cached_property
    def road(self) -> NearbyPoints:
        """Finds places on the same road as this route."""
        return NearbyPoints(SAME_ROAD_MILES, self.half_mile_points)


@dataclass(frozen=True)
class DistinctnessLimits:
    max_overlap: float
    max_time_ratio: float
    max_repeated_miles: float = 5.0


STANDARD_LIMITS = DistinctnessLimits(max_overlap=0.70, max_time_ratio=1.5)
RELAXED_LIMITS = DistinctnessLimits(max_overlap=0.80, max_time_ratio=2.0)


def overlap(a: Route, b: Route) -> float:
    """The larger share, from 0 to 1, of either route that follows the other's roads.

    Looking both ways matters: a long route can contain nearly all of a shorter one while most
    of its own miles are elsewhere.
    """
    return max(_share_on(a, b), _share_on(b, a))


def _share_on(route: Route, other: Route) -> float:
    points = route.mile_points
    return sum(other.road.has_near(point) for point in points) / len(points)


def repeated_miles(route: Route) -> float:
    """Miles driven on road already used, such as into a city and back out."""
    gap = round(REPEATED_AFTER_MILES / REPEATED_STEP_MILES)
    points = route.points_every(REPEATED_STEP_MILES)
    seen = NearbyPoints(REPEATED_ROAD_MILES)
    repeated = 0
    for index, point in enumerate(points):
        # Points are stored only once they are far enough behind to count.
        if index > gap:
            seen.add(points[index - gap - 1])
        repeated += seen.has_near(point)
    return repeated * REPEATED_STEP_MILES


def is_distinct(
    route: Route, accepted: Iterable[Route], fastest_seconds: float, limits: DistinctnessLimits
) -> bool:
    """Whether the route is a real and reasonable choice beside those already accepted."""
    return (
        route.seconds <= limits.max_time_ratio * fastest_seconds
        and all(overlap(route, other) <= limits.max_overlap for other in accepted)
        and repeated_miles(route) <= limits.max_repeated_miles
    )
