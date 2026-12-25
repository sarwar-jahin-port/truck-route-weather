"""Places along a route where the weather is checked, and when the truck gets there."""

from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from itertools import accumulate, pairwise

from planner.domain.geo import Coordinate, interpolate
from planner.domain.routes import Route

CHECKPOINT_INTERVALS_MILES = (10, 25, 50)

# A checkpoint this close to the destination would only repeat it.
MIN_LAST_GAP_MILES = 1.0


@dataclass(frozen=True, slots=True)
class Checkpoint:
    mile: float
    position: Coordinate
    eta: datetime
    represents_miles: float
    """Length of road closer to this checkpoint than to any other."""


def place_checkpoints(route: Route, departure: datetime, interval_miles: int) -> list[Checkpoint]:
    """Checkpoints at the origin, every interval, and at the destination."""
    if departure.tzinfo is None:
        raise ValueError("Departure needs a time zone.")
    if interval_miles not in CHECKPOINT_INTERVALS_MILES:
        raise ValueError(f"Interval must be one of {CHECKPOINT_INTERVALS_MILES}.")

    miles_at = [0.0, *accumulate(route.segment_miles)]
    seconds_at = [0.0, *accumulate(route.segment_seconds)]
    total = miles_at[-1]

    marks = [0.0]
    while (mark := float(len(marks) * interval_miles)) <= total - MIN_LAST_GAP_MILES:
        marks.append(mark)
    marks.append(total)

    checkpoints = []
    for mark, covered in zip(marks, _represented_miles(marks), strict=True):
        segment = min(bisect_right(miles_at, mark), len(route.segment_miles)) - 1
        length = route.segment_miles[segment]
        fraction = min((mark - miles_at[segment]) / length, 1.0) if length else 0.0
        elapsed = seconds_at[segment] + fraction * route.segment_seconds[segment]
        checkpoints.append(
            Checkpoint(
                mile=mark,
                position=interpolate(route.points[segment], route.points[segment + 1], fraction),
                eta=departure + timedelta(seconds=elapsed),
                represents_miles=covered,
            )
        )
    return checkpoints


def _represented_miles(marks: Sequence[float]) -> list[float]:
    middles = [(a + b) / 2 for a, b in pairwise(marks)]
    edges = [marks[0], *middles, marks[-1]]
    return [end - start for start, end in pairwise(edges)]
