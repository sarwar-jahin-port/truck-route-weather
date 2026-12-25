import threading
from collections.abc import Callable, Hashable
from datetime import UTC, datetime, timedelta


class TimedCache[Key: Hashable, Value]:
    """Remembers values for a while. When it is full, the oldest go first."""

    def __init__(
        self,
        keep_for: timedelta,
        max_size: int,
        size_of: Callable[[Value], int] = lambda _: 1,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._keep_for = keep_for
        self._max_size = max_size
        self._size_of = size_of
        self._now = now
        self._entries: dict[Key, tuple[datetime, int, Value]] = {}
        self._lock = threading.Lock()

    def get(self, key: Key) -> Value | None:
        with self._lock:
            entry = self._entries.get(key)
        return entry[2] if entry and self._now() - entry[0] <= self._keep_for else None

    def put(self, key: Key, value: Value) -> None:
        with self._lock:
            self._entries.pop(key, None)  # So that the newest entries are last.
            self._entries[key] = (self._now(), self._size_of(value), value)
            while sum(size for _, size, _ in self._entries.values()) > self._max_size:
                del self._entries[next(iter(self._entries))]
