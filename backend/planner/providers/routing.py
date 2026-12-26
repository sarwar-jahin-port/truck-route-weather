"""Road routes and driving times from an OSRM server."""

from collections.abc import Callable, Sequence
from typing import Any

import httpx
import orjson

from planner.domain.geo import Coordinate
from planner.domain.routes import Route
from planner.providers.errors import NoRouteFound, RoutingUnavailable
from planner.providers.rate_limit import RateLimiter
from planner.providers.retry import get_with_retry

METERS_PER_MILE = 1609.344

# The service moves each place to the nearest road, however far away that is.
MAX_MILES_TO_ROAD = 5.0

_NO_ROUTE_CODES = {"NoRoute", "NoSegment", "NoTable"}


class OsrmClient:
    def __init__(self, http: httpx.Client, limiter: RateLimiter) -> None:
        self._http = http
        self._limiter = limiter

    def alternatives(self, origin: Coordinate, destination: Coordinate) -> list[Route]:
        """The service's own choices, at least one."""
        body = self._route([origin, destination], {"alternatives": "3"})
        for name, place in zip(("origin", "destination"), body.get("waypoints", ()), strict=False):
            if place.get("distance", 0) > MAX_MILES_TO_ROAD * METERS_PER_MILE:
                raise NoRouteFound(f"There is no road near the {name}.")
        return _parse(lambda: [_parse_route(raw, 0, 1) for raw in body["routes"]])

    def routes_via(
        self, origin: Coordinate, vias: Sequence[Coordinate], destination: Coordinate
    ) -> list[Route]:
        """One route through each place, all from a single request.

        The server allows one request a second, so this asks for one long drive: origin, first
        place, destination, back to the origin, second place, and so on. The drives back are
        dropped.
        """
        places = [place for via in vias for place in (origin, via, destination)]
        body = self._route(places, {"continue_straight": "true"})
        return _parse(
            lambda: [_parse_route(body["routes"][0], 3 * i, 3 * i + 2) for i in range(len(vias))]
        )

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

    def _route(self, places: Sequence[Coordinate], options: dict[str, str]) -> dict[str, Any]:
        params = {
            "overview": "full",
            "geometries": "geojson",
            "annotations": "duration,distance",
            **options,
        }
        return self._get("route", places, params)

    def _get(
        self, service: str, places: Sequence[Coordinate], params: dict[str, str]
    ) -> dict[str, Any]:
        path = ";".join(f"{place.lon:.6f},{place.lat:.6f}" for place in places)
        try:
            response = get_with_retry(
                self._http, f"/{service}/v1/driving/{path}", params, self._limiter.wait
            )
        except httpx.TransportError as error:
            raise RoutingUnavailable("The routing service did not respond.") from error
        try:
            body = orjson.loads(response.content)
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


def _parse(read: Callable[[], list[Route]]) -> list[Route]:
    try:
        return read()
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise RoutingUnavailable("The routing service sent an unreadable route.") from error


def _parse_route(raw: dict[str, Any], first_leg: int, end_leg: int) -> Route:
    """The part of a drive from one leg up to, but not including, another."""
    line = raw["geometry"]["coordinates"]
    lengths = [len(leg["annotation"]["distance"]) for leg in raw["legs"]]
    if sum(lengths) != len(line) - 1 or end_leg > len(lengths):
        raise ValueError("The route line does not match its legs.")
    start, end = sum(lengths[:first_leg]), sum(lengths[:end_leg])
    points = tuple(Coordinate(lat, lon) for lon, lat in line[start : end + 1])
    miles: list[float] = []
    seconds: list[float] = []
    for leg in raw["legs"][first_leg:end_leg]:
        miles += [meters / METERS_PER_MILE for meters in leg["annotation"]["distance"]]
        # Segment times leave out delays at turns. Spread those over the leg so that arrival
        # times match the service's own total.
        times = leg["annotation"]["duration"]
        moving = sum(times)
        scale = leg["duration"] / moving if moving else 1.0
        seconds += [time * scale for time in times]
    return Route(points, tuple(miles), tuple(seconds))
