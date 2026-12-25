from collections.abc import Sequence
from datetime import UTC, datetime

import pytest

from planner.domain.borders import Borders, Land
from planner.domain.cities import City
from planner.domain.closures import WinterClosure
from planner.domain.geo import Coordinate
from planner.domain.routes import Route
from planner.providers.errors import NoRouteFound
from planner.providers.map_data import MapData
from planner.services.route_options import NotEnoughRoutes, RouteOption, find_route_options
from tests.helpers import drive

ORIGIN, DESTINATION = Coordinate(40, -100), Coordinate(40, -96)
BASE = drive((40, -100), (40, -96))
NORTHERN = drive((40, -100), (41, -98), (40, -96))
SOUTHERN = drive((40, -100), (39, -98), (40, -96))

NORTH_CITY = City("Northville", "Nebraska", "USA", Coordinate(41, -98), 50_000)
SOUTH_CITY = City("Southton", "Kansas", "USA", Coordinate(39, -98), 40_000)

WINTER, SUMMER = datetime(2026, 12, 25, tzinfo=UTC), datetime(2026, 7, 25, tzinfo=UTC)


def land(country: str, south: float, north: float) -> Land:
    corners = [(south, -110), (north, -110), (north, -90), (south, -90), (south, -110)]
    return Land(country, [Coordinate(lat, lon) for lat, lon in corners])


ONE_COUNTRY = Borders([land("USA", 30, 50)])
BORDER_TO_THE_NORTH = Borders([land("USA", 30, 40.5), land("CAN", 40.5, 50)])
NORTHERN_PASS = WinterClosure("Northern Pass", Coordinate(41, -98), closes=(11, 1), opens=(6, 1))


class FakeRouting:
    """Drives in straight lines and records what was asked for."""

    def __init__(
        self, alternatives: list[Route], blocked: Sequence[Coordinate] | None = ()
    ) -> None:
        self._alternatives = alternatives
        self._blocked = blocked  # None blocks every place.
        self.visited: list[Coordinate] = []

    def alternatives(self, origin: Coordinate, destination: Coordinate) -> list[Route]:
        return self._alternatives

    def routes_via(
        self, origin: Coordinate, vias: Sequence[Coordinate], destination: Coordinate
    ) -> list[Route]:
        self.visited += vias
        if self._blocked is None or not set(self._blocked).isdisjoint(vias):
            raise NoRouteFound
        return [self._through(origin, via, destination) for via in vias]

    def seconds_via(
        self, origin: Coordinate, vias: Sequence[Coordinate], destination: Coordinate
    ) -> list[float | None]:
        return [self._through(origin, via, destination).seconds for via in vias]

    def _through(self, *places: Coordinate) -> Route:
        return drive(*((place.lat, place.lon) for place in places))


def find(
    routing: FakeRouting,
    cities: Sequence[City] = (),
    borders: Borders = ONE_COUNTRY,
    closures: Sequence[WinterClosure] = (),
    departure: datetime = WINTER,
) -> list[RouteOption]:
    map_data = MapData(tuple(cities), borders, tuple(closures))
    return find_route_options(ORIGIN, DESTINATION, departure, routing, map_data)


def test_three_good_alternatives_need_no_extra_requests() -> None:
    routing = FakeRouting([NORTHERN, BASE, SOUTHERN])

    options = find(routing, [NORTH_CITY, SOUTH_CITY])

    assert [option.route for option in options] == [BASE, *sorted([NORTHERN, SOUTHERN], key=_time)]
    assert routing.visited == []


def test_missing_routes_go_through_cities_and_are_named_after_them() -> None:
    routing = FakeRouting([BASE])

    options = find(routing, [NORTH_CITY, SOUTH_CITY])

    assert options[0].name == "Fastest route"
    assert {option.name for option in options[1:]} == {
        "Via Northville, Nebraska",
        "Via Southton, Kansas",
    }
    assert not any(option.is_long_detour for option in options)


def test_a_near_copy_from_the_service_is_not_offered() -> None:
    near_copy = drive((40, -100), (40.005, -98), (40, -96))

    options = find(FakeRouting([BASE, near_copy]), [NORTH_CITY, SOUTH_CITY])

    assert near_copy not in [option.route for option in options]


def test_trips_without_listed_cities_use_points_beside_the_line() -> None:
    options = find(FakeRouting([BASE]))

    assert [option.name for option in options] == ["Fastest route", "Route 2", "Route 3"]


def test_an_unreachable_city_does_not_end_the_search() -> None:
    routing = FakeRouting([BASE], blocked=[NORTH_CITY.position])

    options = find(routing, [NORTH_CITY, SOUTH_CITY])

    assert NORTH_CITY.position in routing.visited
    assert len(options) == 3


def test_a_slow_choice_is_used_only_when_needed_and_is_labelled() -> None:
    slow = drive((40, -100), (39, -98), (40, -96), mph=42)

    options = find(FakeRouting([BASE, NORTHERN, slow], blocked=None))

    assert options[-1].route == slow
    assert [option.is_long_detour for option in options] == [False, False, True]


def test_too_few_distinct_routes_is_an_error() -> None:
    routing = FakeRouting([BASE], blocked=None)

    with pytest.raises(NotEnoughRoutes, match="Only 1"):
        find(routing, [NORTH_CITY, SOUTH_CITY])


def test_a_trip_to_the_same_place_is_refused_without_a_request() -> None:
    routing = FakeRouting([])

    with pytest.raises(NotEnoughRoutes, match="5 miles apart"):
        find_route_options(ORIGIN, ORIGIN, WINTER, routing, MapData((), ONE_COUNTRY, ()))


def test_a_route_through_another_country_is_replaced() -> None:
    options = find(
        FakeRouting([BASE, NORTHERN]), [NORTH_CITY, SOUTH_CITY], borders=BORDER_TO_THE_NORTH
    )

    assert len(options) == 3
    assert not any(BORDER_TO_THE_NORTH.leaves(option.route, "USA") for option in options)


def test_a_trip_between_two_countries_may_cross_the_border() -> None:
    borders = Borders([land("USA", 30, 39.99), land("CAN", 39.99, 50)])
    map_data = MapData((), borders, ())
    routing = FakeRouting([BASE, NORTHERN, SOUTHERN])

    options = find_route_options(Coordinate(39.9, -100), DESTINATION, WINTER, routing, map_data)

    assert NORTHERN in [option.route for option in options]


def test_a_closed_pass_is_avoided_only_in_winter() -> None:
    routes = [BASE, NORTHERN, SOUTHERN]

    winter = find(FakeRouting(routes), closures=[NORTHERN_PASS], departure=WINTER)
    summer = find(FakeRouting(routes), closures=[NORTHERN_PASS], departure=SUMMER)

    assert len(winter) == 3
    assert NORTHERN not in [option.route for option in winter]
    assert NORTHERN in [option.route for option in summer]


def test_the_search_goes_on_when_the_fastest_route_is_not_allowed() -> None:
    closed = WinterClosure("Direct Pass", Coordinate(40, -98), closes=(11, 1), opens=(6, 1))

    options = find(FakeRouting([BASE]), [NORTH_CITY, SOUTH_CITY], closures=[closed])

    assert len(options) == 3
    assert BASE not in [option.route for option in options]


def _time(route: Route) -> float:
    return route.seconds
