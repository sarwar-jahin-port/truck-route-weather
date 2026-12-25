import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from planner.domain.risk import Cause, Risk, RiskLevel, Weather, assess

LOW, MODERATE, HIGH = RiskLevel.LOW, RiskLevel.MODERATE, RiskLevel.HIGH
SEVERE, NO_TRAVEL = RiskLevel.SEVERE, RiskLevel.NO_TRAVEL

LIGHT_LOAD = 10_000


def level(
    wind: float | None = 0, rain: float | None = 0, snow: float | None = 0, load: float = LIGHT_LOAD
) -> RiskLevel | None:
    return assess(Weather(wind, rain, snow), load).level


@pytest.mark.parametrize(
    ("wind", "expected"),
    [
        (0, LOW),
        (24.9, LOW),
        (25, MODERATE),
        (25.1, MODERATE),
        (34.6, MODERATE),  # Not rounded up to 35.
        (34.9, MODERATE),
        (35, HIGH),
        (35.1, HIGH),
        (44.9, HIGH),
        (45, SEVERE),
        (45.1, SEVERE),
        (54.9, SEVERE),
        (55, NO_TRAVEL),
        (55.1, NO_TRAVEL),
    ],
)
def test_wind(wind: float, expected: RiskLevel) -> None:
    assert level(wind=wind) == expected


@pytest.mark.parametrize(
    ("rain", "expected"),
    [
        (0, LOW),
        (0.09, LOW),
        (0.10, MODERATE),
        (0.11, MODERATE),
        (0.24, MODERATE),
        (0.25, HIGH),
        (0.26, HIGH),
        (0.49, HIGH),
        (0.50, SEVERE),
        (0.51, SEVERE),
        (0.99, SEVERE),
        (1.00, SEVERE),
        (1.01, NO_TRAVEL),
    ],
)
def test_rain(rain: float, expected: RiskLevel) -> None:
    assert level(rain=rain) == expected


@pytest.mark.parametrize(
    ("snow", "expected"),
    [
        (0, LOW),
        (0.4, LOW),
        (0.5, MODERATE),
        (0.6, MODERATE),
        (0.9, MODERATE),
        (1.0, HIGH),
        (1.1, HIGH),
        (1.9, HIGH),
        (2.0, SEVERE),
        (2.1, SEVERE),
        (2.9, SEVERE),
        (3.0, SEVERE),
        (3.1, NO_TRAVEL),
    ],
)
def test_snow(snow: float, expected: RiskLevel) -> None:
    assert level(snow=snow) == expected


@pytest.mark.parametrize(
    ("wind", "load", "expected"),
    [
        (34.9, 80_000, MODERATE),
        (35, 40_000, HIGH),
        (35, 40_001, SEVERE),
        (44.9, 40_000, HIGH),
        (44.9, 40_001, SEVERE),
        (45, 30_000, SEVERE),
        (45, 30_001, NO_TRAVEL),
        (54.9, 30_000, SEVERE),
        (54.9, 30_001, NO_TRAVEL),
        (55, 0, NO_TRAVEL),
    ],
)
def test_load_rules(wind: float, load: float, expected: RiskLevel) -> None:
    assert level(wind=wind, load=load) == expected


def test_the_highest_level_wins_and_its_cause_is_named() -> None:
    assert assess(Weather(30, 0.6, 1.5), LIGHT_LOAD) == Risk(SEVERE, (Cause.RAIN,))


def test_every_cause_of_the_highest_level_is_named() -> None:
    assert assess(Weather(36, 0.3, 0), LIGHT_LOAD) == Risk(HIGH, (Cause.WIND, Cause.RAIN))


def test_the_load_is_named_only_when_it_raises_the_level() -> None:
    assert assess(Weather(40, 0, 0), 45_000) == Risk(SEVERE, (Cause.LOAD,))
    assert assess(Weather(60, 0, 0), 45_000) == Risk(NO_TRAVEL, (Cause.WIND,))


def test_low_risk_has_no_cause() -> None:
    assert assess(Weather(5, 0, 0), 80_000) == Risk(LOW)


@pytest.mark.parametrize(
    "weather", [Weather(None, 0, 0), Weather(0, None, 0), Weather(50, 0, None)]
)
def test_missing_values_are_unknown(weather: Weather) -> None:
    assert assess(weather, LIGHT_LOAD) == Risk(level=None)


def test_known_values_can_still_prove_no_travel() -> None:
    assert assess(Weather(None, 1.5, None), LIGHT_LOAD) == Risk(NO_TRAVEL, (Cause.RAIN,))
    assert assess(Weather(45, None, 0), 30_001) == Risk(NO_TRAVEL, (Cause.LOAD,))


@pytest.mark.parametrize("value", [math.nan, math.inf, -0.1])
def test_impossible_values_are_refused(value: float) -> None:
    with pytest.raises(ValueError, match="weather value"):
        Weather(value, 0, 0)
    with pytest.raises(ValueError, match="load weight"):
        assess(Weather(0, 0, 0), value)


amounts = st.floats(min_value=0, max_value=100)
loads = st.floats(min_value=0, max_value=80_000)


@given(amounts, amounts, amounts, loads, amounts, amounts, amounts, loads)
def test_more_of_anything_never_lowers_the_level(
    wind: float,
    rain: float,
    snow: float,
    load: float,
    more_wind: float,
    more_rain: float,
    more_snow: float,
    more_load: float,
) -> None:
    before = level(wind, rain, snow, load)
    after = level(wind + more_wind, rain + more_rain, snow + more_snow, load + more_load)

    assert before is not None
    assert after is not None
    assert after >= before
