from datetime import date

import pytest

from planner.domain.closures import WinterClosure, uses_closed_road
from planner.domain.geo import Coordinate
from tests.helpers import drive

PASS = WinterClosure("High Pass", Coordinate(41, -98), closes=(11, 1), opens=(6, 15))
OVER_PASS = drive((40, -100), (41, -98), (40, -96))
AROUND = drive((40, -100), (39, -98), (40, -96))


@pytest.mark.parametrize(
    ("day", "closed"),
    [
        (date(2026, 10, 31), False),
        (date(2026, 11, 1), True),
        (date(2026, 12, 31), True),
        (date(2027, 1, 1), True),
        (date(2027, 6, 14), True),
        (date(2027, 6, 15), False),
    ],
)
def test_a_closure_runs_over_the_new_year(day: date, closed: bool) -> None:
    assert PASS.is_closed_on(day) is closed


def test_only_routes_over_the_pass_are_affected() -> None:
    winter = date(2026, 12, 25)

    assert uses_closed_road(OVER_PASS, [PASS], winter, winter)
    assert not uses_closed_road(AROUND, [PASS], winter, winter)


def test_a_road_that_closes_during_the_trip_counts() -> None:
    assert uses_closed_road(OVER_PASS, [PASS], date(2026, 10, 31), date(2026, 11, 1))
    assert not uses_closed_road(OVER_PASS, [PASS], date(2026, 10, 30), date(2026, 10, 31))
