import pytest

from planner.domain.geo import Coordinate
from planner.domain.routes import (
    STANDARD_LIMITS,
    DistinctnessLimits,
    Route,
    is_distinct,
    overlap,
    repeated_miles,
)
from tests.helpers import drive

BASE = drive((40, -100), (40, -96))
NORTHERN = drive((40, -100), (41, -98), (40, -96))


def test_route_needs_matching_segments() -> None:
    with pytest.raises(ValueError, match="each segment"):
        Route((Coordinate(40, -100), Coordinate(41, -100)), (1.0, 2.0), (60.0,))


def test_overlap_of_a_route_with_itself_is_complete() -> None:
    assert overlap(BASE, BASE) == 1.0


def test_overlap_counts_a_divided_highway_as_one_road() -> None:
    other_side = drive((40.005, -100), (40.005, -96))

    assert overlap(BASE, other_side) == 1.0


def test_overlap_ignores_a_separate_road() -> None:
    assert overlap(BASE, NORTHERN) < 0.1


def test_overlap_notices_a_route_containing_a_shorter_one() -> None:
    with_loop = drive((40, -100), (40, -96.2), (43, -96.2), (43, -96), (40, -96))

    assert overlap(BASE, with_loop) > 0.9
    assert overlap(BASE, with_loop) == overlap(with_loop, BASE)


def test_repeated_miles_measures_an_out_and_back() -> None:
    twenty_miles_north = 40 + 20 / 69.0
    spur = drive((40, -100), (40, -98), (twenty_miles_north, -98), (40, -98), (40, -96))

    assert repeated_miles(BASE) == 0
    # The turning point itself is not counted until the truck is well clear of it.
    assert repeated_miles(spur) == pytest.approx(19, abs=1)


def test_a_separate_road_is_distinct() -> None:
    assert is_distinct(NORTHERN, [BASE], BASE.seconds, STANDARD_LIMITS)


def test_the_time_limit_is_inclusive() -> None:
    ratio = NORTHERN.seconds / BASE.seconds

    assert is_distinct(NORTHERN, [BASE], BASE.seconds, DistinctnessLimits(0.7, ratio))
    assert not is_distinct(NORTHERN, [BASE], BASE.seconds, DistinctnessLimits(0.7, ratio - 0.001))


def test_a_route_must_differ_from_every_accepted_route() -> None:
    southern = drive((40, -100), (39, -98), (40, -96))

    assert is_distinct(southern, [BASE, NORTHERN], BASE.seconds, STANDARD_LIMITS)
    assert not is_distinct(NORTHERN, [BASE, NORTHERN], BASE.seconds, STANDARD_LIMITS)


def test_a_route_that_doubles_back_is_rejected() -> None:
    spur = drive((40, -100), (41, -98), (41.2, -98), (41, -98), (40, -96))

    assert overlap(spur, BASE) < 0.1
    assert not is_distinct(spur, [BASE], BASE.seconds, STANDARD_LIMITS)
