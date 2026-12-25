"""Finds places, with a second service for when the first refuses."""

import logging
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Protocol

from planner.providers.errors import PlacesUnavailable
from planner.providers.places import Place
from planner.services.timed_cache import TimedCache

KEEP_FOR = timedelta(hours=24)
MAX_KEPT = 2000

# Asking a service that refuses us on every search would be slow and impolite.
PAUSE_AFTER_FAILURE = timedelta(minutes=10)

logger = logging.getLogger(__name__)


class PlaceProvider(Protocol):
    def search(self, text: str) -> list[Place]: ...


class PlaceSearch:
    def __init__(
        self,
        first: PlaceProvider,
        fallback: PlaceProvider,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._first = first
        self._fallback = fallback
        self._now = now
        self._paused_until = datetime.min.replace(tzinfo=UTC)
        self._cache = TimedCache[str, list[Place]](KEEP_FOR, MAX_KEPT, now=now)

    def search(self, text: str) -> list[Place]:
        key = " ".join(text.lower().split())
        places = self._cache.get(key)
        if places is not None:
            return places
        if self._now() >= self._paused_until:
            try:
                places = self._first.search(key)
            except PlacesUnavailable as error:
                logger.warning("Using the fallback place search: %s", error)
                self._paused_until = self._now() + PAUSE_AFTER_FAILURE
            else:
                self._cache.put(key, places)
                return places
        places = self._fallback.search(key)
        # Finding nothing is not kept, because the first service may know the address later.
        if places:
            self._cache.put(key, places)
        return places
