import threading
import time


class RateLimiter:
    """Spaces out the start of calls, across all threads in this process."""

    def __init__(self, seconds_between_calls: float) -> None:
        self._interval = seconds_between_calls
        self._lock = threading.Lock()
        self._next_start = 0.0

    def wait(self) -> None:
        with self._lock:
            now = time.monotonic()
            start = max(now, self._next_start)
            self._next_start = start + self._interval
        time.sleep(start - now)
