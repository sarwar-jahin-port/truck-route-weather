from datetime import UTC, datetime, timedelta

from planner.services.timed_cache import TimedCache

START = datetime(2026, 12, 27, tzinfo=UTC)


def test_values_expire() -> None:
    now = START
    cache = TimedCache[str, int](timedelta(hours=1), max_size=10, now=lambda: now)
    cache.put("a", 1)

    now = START + timedelta(hours=1)
    assert cache.get("a") == 1
    now += timedelta(seconds=1)
    assert cache.get("a") is None


def test_the_oldest_go_first_when_the_total_size_is_too_large() -> None:
    cache = TimedCache[str, str](timedelta(hours=1), max_size=5, size_of=len)
    cache.put("a", "xx")
    cache.put("b", "xx")
    cache.put("a", "xx")  # Now newer than b.
    cache.put("c", "xx")

    assert (cache.get("a"), cache.get("b"), cache.get("c")) == ("xx", None, "xx")
