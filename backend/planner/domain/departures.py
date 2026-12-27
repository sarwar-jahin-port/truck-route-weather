"""Compares leaving at different times."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from planner.domain.ranking import RiskSummary, ScoredRoute, danger
from planner.domain.risk import RiskLevel


@dataclass(frozen=True, slots=True)
class Departure:
    time: datetime
    arrival: datetime
    route: ScoredRoute
    """The best route at this time. It can still be unsafe."""


def worst_level(risk: RiskSummary) -> RiskLevel | None:
    """The highest level on the route. Unknown (None) hides everything except No Travel."""
    if risk.miles_by_level[RiskLevel.NO_TRAVEL] > 0:
        return RiskLevel.NO_TRAVEL
    if risk.unknown_miles > 0:
        return None
    return max((level for level, miles in risk.miles_by_level.items() if miles > 0), default=None)


def first_without_severe(departures: Sequence[Departure]) -> int | None:
    """Position of the first departure that meets nothing worse than High."""
    for index, departure in enumerate(departures):
        worst = worst_level(departure.route.risk)
        if worst is not None and worst < RiskLevel.SEVERE:
            return index
    return None


def lowest_risk(departures: Sequence[Departure]) -> int:
    """Position of the departure with the least danger, or the first of several equal ones.

    Average risk and driving time are left out: a tiny difference is not worth waiting for.
    """
    return min(range(len(departures)), key=lambda index: danger(departures[index].route))
