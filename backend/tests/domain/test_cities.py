from planner.domain.cities import (
    City,
    Detour,
    best_detour,
    cities_beside,
    distinguishing_city,
)
from planner.domain.geo import Coordinate, distance_miles
from tests.helpers import drive

ORIGIN, DESTINATION = Coordinate(40, -100), Coordinate(40, -96)
DIRECT = distance_miles(ORIGIN, DESTINATION)
BASE = drive((40, -100), (40, -96))


def city(
    name: str, lat: float, lon: float, population: int = 100_000, country: str = "USA"
) -> City:
    return City(name, "Nebraska", country, Coordinate(lat, lon), population)


def test_cities_beside_keeps_the_largest_within_reach() -> None:
    small, large = city("Small", 40.5, -98, 1_000), city("Large", 39.5, -98, 500_000)
    far, at_origin = city("Far", 45, -98), city("Next to origin", 40, -99.9)

    found = cities_beside(ORIGIN, DESTINATION, [small, far, large, at_origin], {"USA"}, limit=5)

    assert found == [large, small]
    assert cities_beside(ORIGIN, DESTINATION, [small, large], {"USA"}, limit=1) == [large]


def test_cities_beside_uses_only_the_given_countries() -> None:
    home, abroad = city("Home", 39.5, -98), city("Abroad", 40.5, -98, country="CAN")

    assert cities_beside(ORIGIN, DESTINATION, [home, abroad], {"USA"}, limit=5) == [home]


def test_best_detour_prefers_the_quicker_of_two_similar_cities() -> None:
    quick = Detour(Coordinate(41, -98), BASE.seconds * 1.1)
    slow = Detour(Coordinate(39, -98), BASE.seconds * 1.3)

    assert best_detour([slow, quick], [BASE], DIRECT, BASE.seconds * 1.5) == quick


def test_best_detour_prefers_a_slower_city_that_is_much_further_from_known_routes() -> None:
    close = Detour(Coordinate(40.3, -98), BASE.seconds * 1.02)
    far = Detour(Coordinate(40.8, -98), BASE.seconds * 1.1)

    assert best_detour([close, far], [BASE], DIRECT, BASE.seconds * 1.5) == far


def test_best_detour_skips_cities_on_a_known_route_or_too_slow() -> None:
    on_route = Detour(Coordinate(40.01, -98), BASE.seconds)
    too_slow = Detour(Coordinate(41, -98), BASE.seconds * 1.6)

    assert best_detour([on_route, too_slow], [BASE], DIRECT, BASE.seconds * 1.5) is None


def test_distinguishing_city_is_only_on_that_route() -> None:
    northern = drive((40, -100), (41, -98), (40, -96))
    shared, unique = city("Shared", 40, -99.98, 900_000), city("Unique", 41, -98, 5_000)

    assert distinguishing_city(northern, [BASE], [shared, unique]) == unique
    assert distinguishing_city(BASE, [northern], [shared, unique]) is None
