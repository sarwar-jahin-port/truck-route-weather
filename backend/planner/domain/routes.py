"""Routes, and the rules for telling them apart."""

from collections.abc import Iterable
from dataclasses import dataclass
from functools import cached_property

from planner.domain.geo import Coordinate, NearbyPoints, points_every

# Points this close are on the same road, including the two sides of a divided highway.
SAME_ROAD_MILES = 1.0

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
    others = NearbyPoints(SAME_ROAD_MILES, points_every(other.points, SAME_ROAD_MILES / 2))
    points = points_every(route.points, 1.0)
    return sum(others.has_near(point) for point in points) / len(points)


def repeated_miles(route: Route) -> float:
    """Miles driven on road already used, such as into a city and back out."""
    gap = REPEATED_AFTER_MILES / REPEATED_STEP_MILES
    seen = NearbyPoints(REPEATED_ROAD_MILES)
    repeated = 0
    for index, point in enumerate(points_every(route.points, REPEATED_STEP_MILES)):
        repeated += any(index - earlier > gap for earlier in seen.near(point))
        seen.add(point)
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
