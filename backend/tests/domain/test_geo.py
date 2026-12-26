import itertools
import math

import pytest

from planner.domain.geo import (
    Coordinate,
    NearbyPoints,
    distance_miles,
    interpolate,
    points_beside,
    points_every,
    simplify,
)

DENVER = Coordinate(39.7392, -104.9903)
CHICAGO = Coordinate(41.8781, -87.6298)


def test_distance_matches_a_known_value() -> None:
    assert distance_miles(DENVER, CHICAGO) == pytest.approx(919, abs=3)


def test_points_every_are_evenly_spaced_across_uneven_segments() -> None:
    line = [Coordinate(40, -100), Coordinate(40.013, -100), Coordinate(41, -100)]

    points = points_every(line, [distance_miles(a, b) for a, b in itertools.pairwise(line)], 10)

    assert points[0] == line[0]
    gaps = [distance_miles(a, b) for a, b in itertools.pairwise(points)]
    assert gaps == pytest.approx([10] * 6, abs=0.01)


@pytest.mark.parametrize("latitude", [25.0, 49.0])
def test_nearby_points_respects_the_radius_at_any_us_latitude(latitude: float) -> None:
    index = NearbyPoints(1.0, [Coordinate(latitude, -100)])
    mile_of_longitude = 1 / distance_miles(Coordinate(latitude, 0), Coordinate(latitude, 1))

    assert index.has_near(Coordinate(latitude, -100 + 0.95 * mile_of_longitude))
    assert index.has_near(Coordinate(latitude, -100 - 0.95 * mile_of_longitude))
    assert not index.has_near(Coordinate(latitude, -100 + 1.05 * mile_of_longitude))


def test_points_beside_are_level_with_the_middle_on_both_sides() -> None:
    left, right = points_beside(DENVER, CHICAGO, [0.2, -0.2])

    for point in (left, right):
        assert distance_miles(point, DENVER) == pytest.approx(
            distance_miles(point, CHICAGO), rel=0.05
        )
    direct = distance_miles(DENVER, CHICAGO)
    assert distance_miles(left, right) == pytest.approx(0.4 * direct, rel=0.05)


def test_simplify_drops_points_on_a_line_and_keeps_corners() -> None:
    corner = Coordinate(1, 1)
    line = [Coordinate(0, 0), Coordinate(0.5, 0.50001), corner, Coordinate(1, 2), Coordinate(1, 3)]

    assert simplify(line, 0.001) == [line[0], corner, line[-1]]


def test_simplify_keeps_the_far_point_of_a_loop() -> None:
    line = [Coordinate(0, 0), Coordinate(0, 1), Coordinate(0, 0)]

    assert simplify(line, 0.001) == line


def test_simplify_keeps_a_long_curved_line_within_the_tolerance() -> None:
    # Longer than one piece, with a loop that goes back past its start.
    line = [
        Coordinate(math.sin(step / 40), step / 400 + math.cos(step / 25) / 5) for step in range(900)
    ]
    tolerance = 0.002

    short = simplify(line, tolerance)

    assert len(short) < len(line) / 4
    assert (short[0], short[-1]) == (line[0], line[-1])
    kept = [line.index(point) for point in short]
    for start, end in itertools.pairwise(kept):
        for point in line[start:end]:
            assert _degrees_off(point, line[start], line[end]) <= 1.05 * tolerance


def _degrees_off(point: Coordinate, start: Coordinate, end: Coordinate) -> float:
    """Distance to the closest of many places along a straight line."""
    return min(
        math.dist((point.lat, point.lon), (place.lat, place.lon))
        for place in (interpolate(start, end, share / 500) for share in range(501))
    )
