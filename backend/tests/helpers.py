import itertools

from planner.domain.geo import Coordinate, distance_miles
from planner.domain.routes import Route


def drive(*points: tuple[float, float], mph: float = 60.0) -> Route:
    """A route made of straight lines between (lat, lon) points."""
    places = tuple(Coordinate(lat, lon) for lat, lon in points)
    miles = tuple(distance_miles(a, b) for a, b in itertools.pairwise(places))
    return Route(places, miles, tuple(length / mph * 3600 for length in miles))
