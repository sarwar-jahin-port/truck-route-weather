import pytest

from planner.domain.geo import Coordinate
from planner.providers.time_zones import time_zone_at


@pytest.mark.parametrize(
    ("lat", "lon", "zone"),
    [
        (39.74, -75.55, "America/New_York"),
        (41.88, -87.63, "America/Chicago"),
        (33.45, -112.07, "America/Phoenix"),
        (23.81, 90.41, "Asia/Dhaka"),
    ],
)
def test_each_place_has_its_own_time_zone(lat: float, lon: float, zone: str) -> None:
    assert time_zone_at(Coordinate(lat, lon)).key == zone
