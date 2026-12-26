"""Compares routes and explains the choice to the driver."""

import math
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import IntEnum

from planner.domain.risk import RiskLevel


@dataclass(frozen=True, slots=True)
class RiskSummary:
    miles_by_level: Mapping[RiskLevel, float]
    unknown_miles: float
    average_risk: float | None
    """From 0 (Low) to 4 (No Travel), weighted by distance. None if every mile is Unknown."""


@dataclass(frozen=True, slots=True)
class ScoredRoute:
    id: str
    name: str
    seconds: float
    risk: RiskSummary


@dataclass(frozen=True, slots=True)
class Recommendation:
    route: ScoredRoute | None
    """None when every route has No Travel miles."""
    reasons: tuple[str, ...]


def summarize(stretches: Iterable[tuple[float, RiskLevel | None]]) -> RiskSummary:
    """Add up stretches of road, each given as its miles and its level."""
    miles = dict.fromkeys(RiskLevel, 0.0)
    unknown = 0.0
    for length, level in stretches:
        if level is None:
            unknown += length
        else:
            miles[level] += length
    known = sum(miles.values())
    average = sum(level * length for level, length in miles.items()) / known if known else None
    return RiskSummary(miles, unknown, average)


class _Group(IntEnum):
    COMPLETE = 0
    INCOMPLETE = 1
    UNSAFE = 2


def _group(route: ScoredRoute) -> _Group:
    if route.risk.miles_by_level[RiskLevel.NO_TRAVEL] > 0:
        return _Group.UNSAFE
    return _Group.INCOMPLETE if route.risk.unknown_miles > 0 else _Group.COMPLETE


# Rounding keeps tiny calculation differences from deciding between routes.
def _no_travel_miles(route: ScoredRoute) -> float:
    return round(route.risk.miles_by_level[RiskLevel.NO_TRAVEL], 1)


def _severe_miles(route: ScoredRoute) -> float:
    """Unknown miles count as Severe, or the route with less data would look safer."""
    return round(route.risk.miles_by_level[RiskLevel.SEVERE] + route.risk.unknown_miles, 1)


def _high_miles(route: ScoredRoute) -> float:
    return round(route.risk.miles_by_level[RiskLevel.HIGH], 1)


def _average_risk(route: ScoredRoute) -> float:
    return math.inf if route.risk.average_risk is None else round(route.risk.average_risk, 2)


# In order of importance. Lower is better, and each one matters only if all before it are equal.
_DANGER: tuple[Callable[[ScoredRoute], float], ...] = (
    _group,
    _no_travel_miles,
    _severe_miles,
    _high_miles,
)
_CRITERIA: tuple[Callable[[ScoredRoute], float], ...] = (
    *_DANGER,
    _average_risk,
    lambda route: route.seconds,
)


def danger(route: ScoredRoute) -> list[float]:
    """The part of the ranking about dangerous miles, for comparing the same trip over time."""
    return [criterion(route) for criterion in _DANGER]


def rank(routes: Iterable[ScoredRoute]) -> list[ScoredRoute]:
    """Best first. Routes that are equal in every way keep their order."""
    return sorted(routes, key=lambda route: [criterion(route) for criterion in _CRITERIA])


def recommend(ranked: Sequence[ScoredRoute]) -> Recommendation:
    """Explain the first of the ranked routes, or why none is safe."""
    best, *others = ranked
    if _group(best) is _Group.UNSAFE:
        miles = _miles(_no_travel_miles(best))
        return Recommendation(
            None, (f"Every route has No Travel miles. {best.name} has the fewest: {miles}.",)
        )

    if best.risk.average_risk is None:
        return Recommendation(None, ("There is no forecast for any route.",))

    reasons = [reason for other in others if (reason := _advantage(best, other))]
    fastest = min(ranked, key=lambda route: route.seconds)
    if extra := round((best.seconds - fastest.seconds) / 60):
        reasons.append(f"Takes {_duration(extra)} longer than the fastest route.")
    if best.risk.unknown_miles:
        reasons.append(f"Weather is Unknown for {_miles(best.risk.unknown_miles)} of this route.")
    return Recommendation(best, tuple(reasons))


def _advantage(best: ScoredRoute, other: ScoredRoute) -> str | None:
    """The first thing that makes the best route better than another."""
    if _group(other) is _Group.UNSAFE:
        return f"{other.name} has {_miles(_no_travel_miles(other))} of No Travel weather."
    if _group(best) is not _group(other):
        return f"The forecast for {other.name} is missing for {_miles(other.risk.unknown_miles)}."
    if _severe_miles(best) != _severe_miles(other):
        has_unknown = best.risk.unknown_miles or other.risk.unknown_miles
        label = "Severe or Unknown" if has_unknown else "Severe"
        return _fewer(label, _severe_miles(best), _severe_miles(other), other)
    if _high_miles(best) != _high_miles(other):
        return _fewer("High", _high_miles(best), _high_miles(other), other)
    if _average_risk(best) != _average_risk(other):
        average = f"{_average_risk(best):.2f}, against {_average_risk(other):.2f}"
        return f"Average risk is {average} on {other.name}."
    if minutes := round((other.seconds - best.seconds) / 60):
        return f"Same risk as {other.name}, and {_duration(minutes)} faster."
    return None


def _fewer(label: str, best: float, other: float, other_route: ScoredRoute) -> str:
    return f"{label} miles: {_number(best)}, against {_number(other)} on {other_route.name}."


def _miles(miles: float) -> str:
    # A stretch can be too short to show, but it is never nothing.
    shown = _number(max(miles, 0.1))
    return f"{shown} mile" if shown == "1" else f"{shown} miles"


def _number(value: float) -> str:
    return f"{value:,.1f}".removesuffix(".0")


def _duration(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    parts = [f"{hours} h"] if hours else []
    if rest or not hours:
        parts.append(f"{rest} min")
    return " ".join(parts)
