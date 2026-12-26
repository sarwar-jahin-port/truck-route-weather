from collections.abc import Mapping
from datetime import UTC, datetime, timedelta

import pytest

from planner.domain.departures import Departure, first_without_severe, lowest_risk, worst_level
from planner.domain.ranking import ScoredRoute, summarize
from planner.domain.risk import RiskLevel

START = datetime(2026, 12, 27, 6, tzinfo=UTC)


type Miles = Mapping[RiskLevel, float] | Mapping[RiskLevel | None, float]


def leaving(*trips: Miles) -> list[Departure]:
    """One departure an hour, each given as the miles at each level of its best route."""
    return [
        Departure(
            START + timedelta(hours=hour),
            START + timedelta(hours=hour + 10),
            ScoredRoute("a", "A", 36_000, summarize((n, level) for level, n in miles.items())),
        )
        for hour, miles in enumerate(trips)
    ]


LOW, HIGH = {RiskLevel.LOW: 100.0}, {RiskLevel.LOW: 90.0, RiskLevel.HIGH: 10.0}
SEVERE = {RiskLevel.HIGH: 90.0, RiskLevel.SEVERE: 10.0}
NO_TRAVEL = {RiskLevel.LOW: 99.98, RiskLevel.NO_TRAVEL: 0.02}
PARTLY_UNKNOWN = {RiskLevel.LOW: 90.0, None: 10.0}


@pytest.mark.parametrize(
    ("miles", "level"),
    [
        (LOW, RiskLevel.LOW),
        (HIGH, RiskLevel.HIGH),
        (NO_TRAVEL, RiskLevel.NO_TRAVEL),
        (PARTLY_UNKNOWN, None),
        ({None: 10.0, RiskLevel.NO_TRAVEL: 1.0}, RiskLevel.NO_TRAVEL),
    ],
)
def test_worst_level(miles: Miles, level: RiskLevel | None) -> None:
    assert worst_level(leaving(miles)[0].route.risk) == level


def test_the_first_departure_without_severe_weather_can_have_more_risk_than_a_later_one() -> None:
    departures = leaving(NO_TRAVEL, SEVERE, PARTLY_UNKNOWN, HIGH, LOW, LOW)

    assert first_without_severe(departures) == 3
    assert lowest_risk(departures) == 4


def test_nothing_is_called_free_of_severe_weather_when_every_hour_has_it() -> None:
    departures = leaving(NO_TRAVEL, SEVERE, PARTLY_UNKNOWN)

    assert first_without_severe(departures) is None
    assert lowest_risk(departures) == 1


def test_a_little_moderate_weather_is_not_worth_waiting_for() -> None:
    assert lowest_risk(leaving({RiskLevel.LOW: 90.0, RiskLevel.MODERATE: 10.0}, LOW)) == 0
