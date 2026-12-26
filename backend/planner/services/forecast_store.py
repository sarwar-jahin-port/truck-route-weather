"""Keeps recent forecasts, so that trips share data and survive short failures."""

import logging
import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from itertools import batched
from typing import Protocol

from planner.domain.forecast import Forecast
from planner.domain.geo import Coordinate
from planner.providers.errors import WeatherUnavailable

FRESH_FOR = timedelta(hours=1)
USABLE_FOR = timedelta(hours=6)

PLACES_PER_CALL = 100
CALLS_AT_ONCE = 4  # The free weather service refuses more than about 5.
MAX_KEPT = 2000  # About 100 MB.

logger = logging.getLogger(__name__)


class WeatherProvider(Protocol):
    def forecasts(self, places: Sequence[Coordinate]) -> list[Forecast]: ...


@dataclass(frozen=True, slots=True)
class ForecastSet:
    by_cell: Mapping[Coordinate, Forecast]
    fetched_at: datetime
    """When the oldest forecast in the set was fetched."""
    is_stale: bool


@dataclass(frozen=True, slots=True)
class _Kept:
    forecast: Forecast
    fetched_at: datetime


class ForecastStore:
    def __init__(
        self, provider: WeatherProvider, now: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self._provider = provider
        self._now = now
        self._kept: dict[Coordinate, _Kept] = {}
        # Held while fetching, so that two people planning the same trip cause one fetch.
        self._fetching = threading.Lock()

    def get(self, cells: Iterable[Coordinate]) -> ForecastSet:
        """Forecasts for all cells, or an error if any has no usable one."""
        wanted = list(dict.fromkeys(cells))
        if not wanted:
            raise ValueError("At least one cell is needed.")
        found = self._recent(wanted, FRESH_FOR)
        if len(found) < len(wanted):
            with self._fetching:
                # Another request may have fetched some of them while this one waited.
                found = self._recent(wanted, FRESH_FOR)
                missing = [cell for cell in wanted if cell not in found]
                fetched, error = self._fetch(missing)
                found = {**self._recent(wanted, USABLE_FOR), **fetched}
                self._keep(fetched)
            if error:
                without = len(wanted) - len(found)
                logger.warning(
                    "Weather fetch failed: %s Cells without usable data: %d.", error, without
                )
                if without:
                    raise error
        oldest = min(kept.fetched_at for kept in found.values())
        return ForecastSet(
            by_cell={cell: found[cell].forecast for cell in wanted},
            fetched_at=oldest,
            is_stale=self._now() - oldest > FRESH_FOR,
        )

    def _recent(self, cells: Iterable[Coordinate], age: timedelta) -> dict[Coordinate, _Kept]:
        now = self._now()
        kept = ((cell, self._kept.get(cell)) for cell in cells)
        return {cell: entry for cell, entry in kept if entry and now - entry.fetched_at <= age}

    def _fetch(
        self, cells: Sequence[Coordinate]
    ) -> tuple[dict[Coordinate, _Kept], WeatherUnavailable | None]:
        """What could be fetched, and an error if some could not."""
        fetched: dict[Coordinate, _Kept] = {}
        error: WeatherUnavailable | None = None
        now = self._now()
        batches = list(batched(cells, PLACES_PER_CALL, strict=False))
        with ThreadPoolExecutor(max_workers=CALLS_AT_ONCE) as pool:
            # The copied context carries the request ID into the logs of each thread.
            calls = [
                pool.submit(copy_context().run, self._provider.forecasts, batch)
                for batch in batches
            ]
        for batch, call in zip(batches, calls, strict=True):
            try:
                forecasts = call.result()
            except WeatherUnavailable as failure:
                error = failure
                continue
            for cell, forecast in zip(batch, forecasts, strict=True):
                fetched[cell] = _Kept(forecast, now)
        return fetched, error

    def _keep(self, fetched: Mapping[Coordinate, _Kept]) -> None:
        for cell, entry in fetched.items():
            self._kept.pop(cell, None)  # So that the newest entries are last.
            self._kept[cell] = entry
        while len(self._kept) > MAX_KEPT:
            del self._kept[next(iter(self._kept))]
