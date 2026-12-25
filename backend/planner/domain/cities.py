"""Cities used to steer extra routes and to name them."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass

from planner.domain.geo import Coordinate, NearbyPoints, distance_miles, points_every
from planner.domain.routes import Route

# A city is beside the corridor if passing through it adds at most this much straight distance.
MAX_DETOUR_RATIO = 1.5
# Cities near either end would not change most of the trip.
MIN_END_SHARE = 0.12

MIN_OFF_ROUTE_MILES = 5.0
MIN_OFF_ROUTE_SHARE = 0.06
# Reward cities far from existing routes, up to a point, against the extra time they cost.
OFF_ROUTE_WEIGHT = 1.5
OFF_ROUTE_SHARE_CAP = 0.20

ON_ROUTE_MILES = 8.0


@dataclass(frozen=True, slots=True)
class City:
    name: str
    region: str  # State or province in the US and Canada, country elsewhere.
    country: str
    position: Coordinate
    population: int


@dataclass(frozen=True, slots=True)
class Detour:
    """A place to drive through, and the time from origin to destination that way."""

    position: Coordinate
    seconds: float
    city: City | None = None


def cities_beside(
    origin: Coordinate,
    destination: Coordinate,
    cities: Sequence[City],
    countries: Collection[str],
    limit: int,
) -> list[City]:
    """The largest cities in these countries that a reasonable detour could pass through."""
    direct = distance_miles(origin, destination)
    found = []
    for city in cities:
        if city.country not in countries:
            continue
        before = distance_miles(origin, city.position)
        after = distance_miles(city.position, destination)
        if (
            before + after <= MAX_DETOUR_RATIO * direct
            and min(before, after) >= MIN_END_SHARE * direct
        ):
            found.append(city)
    return sorted(found, key=lambda city: city.population, reverse=True)[:limit]


def best_detour(
    detours: Sequence[Detour],
    known: Sequence[Route],
    direct_miles: float,
    max_seconds: float,
) -> Detour | None:
    """The detour most likely to give a quick route that is unlike the known ones."""
    fastest = min(route.seconds for route in known)
    road_points = [point for route in known for point in points_every(route.points, 5.0)]
    min_off_route = max(MIN_OFF_ROUTE_MILES, MIN_OFF_ROUTE_SHARE * direct_miles)

    best: tuple[float, Detour] | None = None
    for detour in detours:
        if detour.seconds > max_seconds:
            continue
        off_route = min(distance_miles(detour.position, point) for point in road_points)
        if off_route < min_off_route:
            continue
        reward = OFF_ROUTE_WEIGHT * min(off_route / direct_miles, OFF_ROUTE_SHARE_CAP)
        score = detour.seconds / fastest - reward
        if best is None or score < best[0]:
            best = (score, detour)
    return best[1] if best else None


def distinguishing_city(
    route: Route, others: Sequence[Route], cities: Sequence[City]
) -> City | None:
    """The largest city on this route that is on none of the others."""
    on_route = NearbyPoints(ON_ROUTE_MILES, points_every(route.points, 2.0))
    elsewhere = NearbyPoints(
        ON_ROUTE_MILES, (point for other in others for point in points_every(other.points, 2.0))
    )
    matches = [
        city
        for city in cities
        if on_route.has_near(city.position) and not elsewhere.has_near(city.position)
    ]
    return max(matches, key=lambda city: city.population, default=None)
