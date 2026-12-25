"""Roads that close every winter."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from planner.domain.geo import Coordinate, NearbyPoints, points_every
from planner.domain.routes import Route

ON_ROAD_MILES = 0.5

type MonthDay = tuple[int, int]


@dataclass(frozen=True, slots=True)
class WinterClosure:
    """A road that is usually closed from one date until another in the next year."""

    name: str
    position: Coordinate
    closes: MonthDay
    opens: MonthDay

    def is_closed_on(self, day: date) -> bool:
        return (day.month, day.day) >= self.closes or (day.month, day.day) < self.opens


def uses_closed_road(
    route: Route, closures: Iterable[WinterClosure], first_day: date, last_day: date
) -> bool:
    """Whether the route uses a road that is usually closed on any day of the trip."""
    days = [first_day + timedelta(days=n) for n in range((last_day - first_day).days + 1)]
    closed = NearbyPoints(
        ON_ROAD_MILES,
        (road.position for road in closures if any(road.is_closed_on(day) for day in days)),
    )
    return any(closed.has_near(point) for point in points_every(route.points, ON_ROAD_MILES))
