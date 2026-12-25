import pytest

from planner.domain.geo import Coordinate
from planner.providers.map_data import load_map_data


def test_cities_cover_the_us_and_the_world() -> None:
    cities = load_map_data().cities

    names = {(city.name, city.region) for city in cities}
    assert {("Chicago", "Illinois"), ("Toronto", "Ontario"), ("London", "United Kingdom")} <= names
    assert len({city.region for city in cities}) > 200
    assert all(-90 <= city.position.lat <= 90 for city in cities)
    assert all(-180 <= city.position.lon <= 180 for city in cities)


@pytest.mark.parametrize(
    ("place", "country"),
    [
        (Coordinate(41.88, -87.63), "USA"),  # Chicago
        (Coordinate(40.65, -73.95), "USA"),  # Brooklyn, on an island left out of the outlines
        (Coordinate(42.31, -83.04), "CAN"),  # Windsor, across the river from Detroit
        (Coordinate(23.81, 90.41), "BGD"),  # Dhaka
        (Coordinate(-33.87, 151.21), "AUS"),  # Sydney
    ],
)
def test_outlines_give_the_right_country(place: Coordinate, country: str) -> None:
    assert load_map_data().borders.land_at(place).country == country


def test_alaska_is_separate_from_the_mainland() -> None:
    borders = load_map_data().borders

    seattle, anchorage = Coordinate(47.61, -122.33), Coordinate(61.22, -149.90)

    assert borders.land_at(seattle) is not borders.land_at(anchorage)


def test_winter_closures_have_real_dates_and_places() -> None:
    closures = load_map_data().closures

    assert "Tioga Pass, California" in {road.name for road in closures}
    borders = load_map_data().borders
    for road in closures:
        assert borders.land_at(road.position).country == "USA"
        assert 10 <= road.closes[0] <= 12
        assert 4 <= road.opens[0] <= 7
