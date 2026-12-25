"""Connects the planner to the outside services named in the settings."""

import logging
import time
from datetime import timedelta
from functools import cache

import httpx
from django.conf import settings

from planner.providers.map_data import load_map_data
from planner.providers.places import PhotonClient, Place
from planner.providers.rate_limit import RateLimiter
from planner.providers.routing import OsrmClient
from planner.providers.weather import OpenMeteoClient
from planner.services.forecast_store import ForecastStore
from planner.services.timed_cache import TimedCache
from planner.services.trip_planner import TripPlanner

USER_AGENT = "truck-route-weather/1.0"
ROUTING_SECONDS_BETWEEN_REQUESTS = 1.0
KEEP_CONNECTION_SECONDS = 60  # Opening one takes several round trips.

logger = logging.getLogger("planner.providers")


@cache
def trip_planner() -> TripPlanner:
    weather_key = {"apikey": settings.WEATHER_API_KEY} if settings.WEATHER_API_KEY else {}
    routing = _client("routing", settings.ROUTING_BASE_URL, timeout=15)
    weather = _client("weather", settings.WEATHER_BASE_URL, timeout=8, params=weather_key)
    return TripPlanner(
        OsrmClient(routing, RateLimiter(ROUTING_SECONDS_BETWEEN_REQUESTS)),
        ForecastStore(OpenMeteoClient(weather)),
        load_map_data(),
    )


class PlaceSearch:
    def __init__(self, client: PhotonClient) -> None:
        self._client = client
        self._cache = TimedCache[str, list[Place]](timedelta(hours=24), max_size=2000)

    def search(self, text: str) -> list[Place]:
        key = " ".join(text.lower().split())
        places = self._cache.get(key)
        if places is None:
            places = self._client.search(key)
            self._cache.put(key, places)
        return places


@cache
def place_search() -> PlaceSearch:
    return PlaceSearch(PhotonClient(_client("places", settings.GEOCODING_BASE_URL, timeout=5)))


def _client(
    name: str, base_url: str, timeout: float, params: dict[str, str] | None = None
) -> httpx.Client:
    """Logs each call without its address, because that contains the trip's locations."""

    def started(request: httpx.Request) -> None:
        request.extensions["started"] = time.monotonic()

    def finished(response: httpx.Response) -> None:
        took = time.monotonic() - response.request.extensions["started"]
        logger.info("%s answered %d in %.0f ms.", name, response.status_code, took * 1000)

    return httpx.Client(
        base_url=base_url,
        params=params,
        timeout=timeout,
        limits=httpx.Limits(keepalive_expiry=KEEP_CONNECTION_SECONDS),
        headers={"User-Agent": USER_AGENT},
        event_hooks={"request": [started], "response": [finished]},
    )
