"""Road routes and driving times from an OSRM server."""

from collections.abc import Sequence
from typing import Any

import httpx

from planner.domain.geo import Coordinate
from planner.domain.routes import Route
from planner.providers.errors import NoRouteFound, RoutingUnavailable
from planner.providers.rate_limit import RateLimiter

METERS_PER_MILE = 1609.344

_NO_ROUTE_CODES = {"NoRoute", "NoSegment", "NoTable"}


class OsrmClient:
    def __init__(self, http: httpx.Client, limiter: RateLimiter) -> None:
        self._http = http
        self._limiter = limiter

    def alternatives(self, origin: Coordinate, destination: Coordinate) -> list[Route]:
        """The service's own choices, at least one."""
        return self._routes([origin, destination], {"alternatives": "3"})

    def route_via(self, origin: Coordinate, via: Coordinate, destination: Coordinate) -> Route:
        return self._routes([origin, via, destination], {"continue_straight": "true"})[0]

    def seconds_via(
        self, origin: Coordinate, vias: Sequence[Coordinate], destination: Coordinate
    ) -> list[float | None]:
        """Driving time through each place, or None where it cannot be reached."""
        if not vias:
            return []
        body = self._get("table", [origin, *vias, destination], {"annotations": "duration"})
        try:
            times = body["durations"]
            return [
                None if times[0][i] is None or times[i][-1] is None else times[0][i] + times[i][-1]
                for i in range(1, len(vias) + 1)
            ]
        except (KeyError, IndexError, TypeError) as error:
            raise RoutingUnavailable("The routing service sent unreadable times.") from error

    def _routes(self, places: Sequence[Coordinate], options: dict[str, str]) -> list[Route]:
        params = {
            "overview": "full",
            "geometries": "geojson",
            "annotations": "duration,distance",
            **options,
        }
        body = self._get("route", places, params)
        try:
            return [_parse_route(route) for route in body["routes"]]
        except (KeyError, IndexError, TypeError, ValueError) as error:
            raise RoutingUnavailable("The routing service sent an unreadable route.") from error

    def _get(
        self, service: str, places: Sequence[Coordinate], params: dict[str, str]
    ) -> dict[str, Any]:
        path = ";".join(f"{place.lon:.6f},{place.lat:.6f}" for place in places)
        response = self._send(f"/{service}/v1/driving/{path}", params)
        try:
            body = response.json()
            code = body["code"]
        except (ValueError, KeyError, TypeError) as error:
            raise RoutingUnavailable(
                f"The routing service answered with status {response.status_code}."
            ) from error
        if code in _NO_ROUTE_CODES:
            raise NoRouteFound("No road connects these places.")
        if code != "Ok":
            raise RoutingUnavailable(f"The routing service answered {code}.")
        result: dict[str, Any] = body
        return result

    def _send(self, url: str, params: dict[str, str]) -> httpx.Response:
        """Retry once after a temporary failure, but never after a rate limit."""
        for attempt in (1, 2):
            self._limiter.wait()
            try:
                response = self._http.get(url, params=params)
            except httpx.TransportError as error:
                if attempt == 2:
                    raise RoutingUnavailable("The routing service did not respond.") from error
                continue
            if response.status_code < 500 or attempt == 2:
                return response
        raise AssertionError("unreachable")


def _parse_route(raw: dict[str, Any]) -> Route:
    points = tuple(Coordinate(lat, lon) for lon, lat in raw["geometry"]["coordinates"])
    miles: list[float] = []
    seconds: list[float] = []
    for leg in raw["legs"]:
        miles += [meters / METERS_PER_MILE for meters in leg["annotation"]["distance"]]
        # Segment times leave out delays at turns. Spread those over the leg so that arrival
        # times match the service's own total.
        times = leg["annotation"]["duration"]
        moving = sum(times)
        scale = leg["duration"] / moving if moving else 1.0
        seconds += [time * scale for time in times]
    return Route(points, tuple(miles), tuple(seconds))
