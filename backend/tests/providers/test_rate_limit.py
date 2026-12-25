import pytest

from planner.providers.rate_limit import RateLimiter


def test_calls_are_spaced_only_when_needed(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 100.0
    waits: list[float] = []
    monkeypatch.setattr("time.monotonic", lambda: now)
    monkeypatch.setattr("time.sleep", waits.append)
    limiter = RateLimiter(1.0)

    limiter.wait()
    limiter.wait()
    now = 105.0
    limiter.wait()

    assert waits == [0, 1.0, 0]
