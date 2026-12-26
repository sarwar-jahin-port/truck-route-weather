"""Connects the planner to the outside services named in the settings."""

import logging
import time
from functools import cache

import httpx
from django.conf import settings

from planner.providers.map_data import load_map_data
from planner.providers.places import OpenMeteoPlaces, PhotonClient
from planner.providers.rate_limit import RateLimiter
from planner.providers.routing import OsrmClient
from planner.providers.weather import OpenMeteoClient
from planner.services.forecast_store import ForecastStore
from planner.services.place_search import PlaceSearch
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


@cache
def place_search() -> PlaceSearch:
    first = _client("places", settings.GEOCODING_BASE_URL, timeout=5)
    second = _client("fallback places", settings.GEOCODING_FALLBACK_BASE_URL, timeout=5)
    return PlaceSearch(PhotonClient(first), OpenMeteoPlaces(second))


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
