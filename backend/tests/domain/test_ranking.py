from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st

from planner.domain.checkpoints import CHECKPOINT_INTERVALS_MILES, place_checkpoints
from planner.domain.ranking import (
    Recommendation,
    RiskSummary,
    ScoredRoute,
    rank,
    recommend,
    summarize,
)
from planner.domain.risk import RiskLevel
from tests.helpers import drive

HOUR = 3600.0
LENGTH = 1000.0


def route(
    name: str,
    *,
    no_travel: float = 0,
    severe: float = 0,
    high: float = 0,
    moderate: float = 0,
    unknown: float = 0,
    hours: float = 10,
) -> ScoredRoute:
    """A 1,000-mile route. Miles not listed are Low."""
    low = LENGTH - no_travel - severe - high - moderate - unknown
    risk = summarize(
        [
            (low, RiskLevel.LOW),
            (moderate, RiskLevel.MODERATE),
            (high, RiskLevel.HIGH),
            (severe, RiskLevel.SEVERE),
            (no_travel, RiskLevel.NO_TRAVEL),
            (unknown, None),
        ]
    )
    return ScoredRoute(name, name, hours * HOUR, risk)


def test_summary_adds_miles_and_weights_the_average_by_distance() -> None:
    summary = summarize(
        [(10, RiskLevel.LOW), (30, RiskLevel.SEVERE), (10, RiskLevel.LOW), (50, None)]
    )

    assert summary.miles_by_level[RiskLevel.LOW] == 20
    assert summary.miles_by_level[RiskLevel.SEVERE] == 30
    assert summary.miles_by_level[RiskLevel.HIGH] == 0
    assert summary.unknown_miles == 50
    assert summary.average_risk == pytest.approx(90 / 50)


def test_average_risk_is_missing_when_every_mile_is_unknown() -> None:
    assert summarize([(10, None)]).average_risk is None


@given(
    st.lists(st.sampled_from([*RiskLevel, None]), min_size=1),
    st.sampled_from(CHECKPOINT_INTERVALS_MILES),
)
def test_miles_by_level_add_up_to_the_route(levels: list[RiskLevel | None], interval: int) -> None:
    trip = drive((40, -100), (41, -98), (40, -96))
    checkpoints = place_checkpoints(trip, datetime(2026, 12, 27, tzinfo=UTC), interval)

    summary = summarize(
        (checkpoint.represents_miles, levels[index % len(levels)])
        for index, checkpoint in enumerate(checkpoints)
    )

    total = sum(summary.miles_by_level.values()) + summary.unknown_miles
    assert total == pytest.approx(trip.miles)


@pytest.mark.parametrize(
    ("better", "worse"),
    [
        # Each pair is equal on everything more important, and worse on what matters less.
        pytest.param(route("a", severe=10, high=99), route("b", severe=20), id="severe"),
        pytest.param(route("a", high=10, moderate=900), route("b", high=20), id="high"),
        pytest.param(route("a", moderate=100, hours=20), route("b", moderate=200), id="average"),
        pytest.param(route("a", hours=9), route("b", hours=10), id="time"),
        pytest.param(
            route("a", severe=900, hours=30), route("b", no_travel=0.01), id="no-travel-is-last"
        ),
        pytest.param(route("a", severe=900), route("b", unknown=1), id="complete-before-unknown"),
        pytest.param(route("a", unknown=900), route("b", no_travel=1), id="unknown-before-unsafe"),
        pytest.param(
            route("a", no_travel=10, severe=500), route("b", no_travel=20), id="fewest-no-travel"
        ),
        pytest.param(
            route("a", unknown=5, severe=10), route("b", unknown=500), id="unknown-is-not-safer"
        ),
    ],
)
def test_ranking(better: ScoredRoute, worse: ScoredRoute) -> None:
    assert rank([worse, better]) == [better, worse]
    assert rank([better, worse]) == [better, worse]


def test_tiny_calculation_differences_do_not_decide() -> None:
    faster = route("a", severe=10.0000001, hours=9)
    slower = route("b", severe=10, hours=10)

    assert rank([slower, faster]) == [faster, slower]


def test_a_route_with_no_known_weather_ranks_after_one_with_some() -> None:
    all_unknown = ScoredRoute("a", "a", HOUR, summarize([(100, None)]))
    some_known = ScoredRoute("b", "b", HOUR, summarize([(100, None), (10, RiskLevel.MODERATE)]))

    assert rank([all_unknown, some_known]) == [some_known, all_unknown]


@pytest.mark.parametrize(
    ("best", "other", "reason"),
    [
        (route("A"), route("B", no_travel=12), "B has 12 miles of No Travel weather."),
        (route("A"), route("B", unknown=30.5), "The forecast for B is missing for 30.5 miles."),
        (route("A"), route("B", severe=84), "Severe miles: 0, against 84 on B."),
        (route("A", high=3), route("B", high=1), "High miles: 1, against 3 on A."),
        (
            route("A", moderate=100),
            route("B", moderate=200),
            "Average risk is 0.10, against 0.20 on B.",
        ),
        (route("A", hours=9.5), route("B"), "Same risk as B, and 30 min faster."),
    ],
)
def test_the_deciding_difference_is_the_reason(
    best: ScoredRoute, other: ScoredRoute, reason: str
) -> None:
    assert recommend(rank([other, best])).reasons[0] == reason


def test_the_extra_time_is_admitted() -> None:
    safe, fast = route("Via Indianapolis", hours=16), route("Fastest route", high=50, hours=14)

    result = recommend(rank([fast, safe]))

    assert result.route == safe
    assert result.reasons == (
        "High miles: 0, against 50 on Fastest route.",
        "Takes 2 h longer than the fastest route.",
    )


def test_nothing_is_recommended_without_any_forecast() -> None:
    unknown = ScoredRoute("a", "a", HOUR, summarize([(100, None)]))

    assert recommend([unknown]) == Recommendation(None, ("There is no forecast for any route.",))


def test_unknown_weather_on_the_best_route_is_a_warning() -> None:
    result = recommend(rank([route("A", unknown=30), route("B", unknown=40)]))

    assert result.reasons == (
        "Severe or Unknown miles: 30, against 40 on B.",
        "Weather is Unknown for 30 miles of this route.",
    )


def test_nothing_is_recommended_when_every_route_is_unsafe() -> None:
    result = recommend(rank([route("A", no_travel=20), route("B", no_travel=0.02)]))

    assert result.route is None
    assert result.reasons == ("Every route has No Travel miles. B has the fewest: 0.1 miles.",)


def test_equal_routes_need_no_reason() -> None:
    assert recommend(rank([route("A"), route("B")])).reasons == ()


def test_summaries_are_plain_values() -> None:
    assert summarize([]) == RiskSummary(dict.fromkeys(RiskLevel, 0.0), 0.0, None)
