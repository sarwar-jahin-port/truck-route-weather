from planner.domain.borders import Borders, Land
from planner.domain.geo import Coordinate
from tests.helpers import drive


def box(country: str, south: float, west: float, north: float, east: float) -> Land:
    corners = [(south, west), (north, west), (north, east), (south, east), (south, west)]
    return Land(country, [Coordinate(lat, lon) for lat, lon in corners])


HOME = box("AAA", 40, -100, 42, -90)
ISLAND = box("AAA", 50, -100, 52, -90)
NEIGHBOUR = box("BBB", 42, -100, 44, -90)
BORDERS = Borders([HOME, ISLAND, NEIGHBOUR])


def test_land_at_finds_the_land_under_a_place_or_the_nearest() -> None:
    assert BORDERS.land_at(Coordinate(41, -95)) is HOME
    assert BORDERS.land_at(Coordinate(51, -95)) is ISLAND
    assert BORDERS.land_at(Coordinate(39.9, -99.9)) is HOME


def test_contains_handles_a_bay() -> None:
    corners = [(0, 0), (0, 10), (10, 10), (10, 6), (2, 5), (10, 4), (10, 0), (0, 0)]
    bay = Land("AAA", [Coordinate(lat, lon) for lat, lon in corners])

    assert bay.contains(Coordinate(5, 2))
    assert bay.contains(Coordinate(5, 8))
    assert not bay.contains(Coordinate(8, 5))
    assert not bay.contains(Coordinate(5, 11))


def test_a_shortcut_through_the_neighbour_leaves_the_country() -> None:
    assert BORDERS.leaves(drive((41, -99), (42.5, -95), (41, -91)), "AAA")


def test_a_road_beside_the_border_does_not_leave_the_country() -> None:
    assert not BORDERS.leaves(drive((41, -99), (41.99, -95), (41, -91)), "AAA")
    # Two miles over the line is within the error of the outlines.
    assert not BORDERS.leaves(drive((42.029, -99), (42.029, -91)), "AAA")


def test_crossing_water_does_not_leave_the_country() -> None:
    assert not BORDERS.leaves(drive((41, -99), (39, -95), (41, -91)), "AAA")
