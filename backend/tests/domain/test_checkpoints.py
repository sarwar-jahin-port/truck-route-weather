from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given
from hypothesis import strategies as st

from planner.domain.checkpoints import CHECKPOINT_INTERVALS_MILES, place_checkpoints
from planner.domain.geo import Coordinate, distance_miles
from planner.domain.routes import Route
from tests.helpers import drive

DEPARTURE = datetime(2026, 12, 27, 6, 0, tzinfo=UTC)


def straight(*segments: tuple[float, float]) -> Route:
    """A route heading north, from (miles, seconds) segments."""
    points, lat = [Coordinate(30.0, -100.0)], 30.0
    for miles, _ in segments:
        lat += miles / 69.0
        points.append(Coordinate(lat, -100.0))
    return Route(tuple(points), tuple(m for m, _ in segments), tuple(s for _, s in segments))


def test_checkpoints_are_at_the_origin_each_interval_and_the_destination() -> None:
    checkpoints = place_checkpoints(straight((110, 7200)), DEPARTURE, 25)

    assert [checkpoint.mile for checkpoint in checkpoints] == pytest.approx(
        [0, 25, 50, 75, 100, 110]
    )
    assert [checkpoint.represents_miles for checkpoint in checkpoints] == pytest.approx(
        [12.5, 25, 25, 25, 17.5, 5]
    )


def test_eta_reflects_a_slow_stretch() -> None:
    # 50 miles in one hour, then 50 miles in two hours.
    checkpoints = place_checkpoints(straight((50, 3600), (50, 7200)), DEPARTURE, 25)

    assert [checkpoint.eta - DEPARTURE for checkpoint in checkpoints] == [
        timedelta(0),
        timedelta(minutes=30),
        timedelta(hours=1),
        timedelta(hours=2),
        timedelta(hours=3),
    ]


def test_positions_lie_along_the_route() -> None:
    route = drive((40, -100), (40, -99), (41, -99))

    for checkpoint in place_checkpoints(route, DEPARTURE, 10):
        if checkpoint.mile < route.segment_miles[0]:
            travelled = distance_miles(route.points[0], checkpoint.position)
            assert travelled == pytest.approx(checkpoint.mile, abs=0.1)
        else:
            assert checkpoint.position.lon == pytest.approx(-99)


@pytest.mark.parametrize("miles", [100.0, 100.9])
def test_no_checkpoint_just_before_the_destination(miles: float) -> None:
    checkpoints = place_checkpoints(straight((miles, 7200)), DEPARTURE, 50)

    assert [checkpoint.mile for checkpoint in checkpoints] == [0, 50, miles]


def test_a_trip_shorter_than_the_interval_has_both_ends() -> None:
    checkpoints = place_checkpoints(straight((8, 600)), DEPARTURE, 50)

    assert [checkpoint.mile for checkpoint in checkpoints] == [0, 8]


def test_segments_without_length_are_handled() -> None:
    checkpoints = place_checkpoints(straight((0, 0), (25, 1800), (0, 0), (25, 1800)), DEPARTURE, 25)

    assert [checkpoint.mile for checkpoint in checkpoints] == [0, 25, 50]
    assert checkpoints[-1].eta == DEPARTURE + timedelta(hours=1)


def test_departure_needs_a_time_zone() -> None:
    with pytest.raises(ValueError, match="time zone"):
        place_checkpoints(straight((50, 3600)), datetime(2026, 12, 27, 6, 0), 25)


def test_only_the_offered_intervals_are_accepted() -> None:
    with pytest.raises(ValueError, match="Interval"):
        place_checkpoints(straight((50, 3600)), DEPARTURE, 30)


@given(
    segments=st.lists(st.tuples(st.floats(0.01, 40), st.floats(1, 4000)), min_size=1, max_size=60),
    interval=st.sampled_from(CHECKPOINT_INTERVALS_MILES),
)
def test_checkpoints_always_cover_the_route_in_order(
    segments: list[tuple[float, float]], interval: int
) -> None:
    route = straight(*segments)

    checkpoints = place_checkpoints(route, DEPARTURE, interval)

    covered = sum(checkpoint.represents_miles for checkpoint in checkpoints)
    assert covered == pytest.approx(route.miles)
    assert all(checkpoint.represents_miles >= 0 for checkpoint in checkpoints)
    etas = [checkpoint.eta for checkpoint in checkpoints]
    assert etas == sorted(etas)
    assert (etas[-1] - DEPARTURE).total_seconds() == pytest.approx(route.seconds, abs=0.001)
