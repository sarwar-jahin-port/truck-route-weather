"""Finds three distinct routes for a trip."""

import math
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from planner.domain.cities import City, Detour, best_detour, cities_beside, distinguishing_city
from planner.domain.closures import uses_closed_road
from planner.domain.geo import Coordinate, distance_miles, points_beside
from planner.domain.routes import (
    RELAXED_LIMITS,
    STANDARD_LIMITS,
    DistinctnessLimits,
    Route,
    is_distinct,
)
from planner.providers.errors import NoRouteFound
from planner.providers.map_data import MapData

ROUTES_WANTED = 3
MIN_TRIP_MILES = 5.0
MAX_CITIES = 90  # The public routing server accepts 100 places, including both ends.

# The routing service allows one request a second, so each asks for several routes.
MAX_ROUTES_PER_REQUEST = 3

# Short trips may have no listed city beside them, so plain points are tried next.
POINT_SHARES = (0.2, -0.2, 0.35, -0.35)

# After a poor result, its neighbours would mostly follow the same roads.
SKIP_NEAR_TRIED_SHARE = 0.12


class NotEnoughRoutes(Exception):
    """Fewer than three distinct routes exist for this trip."""


class RoutingProvider(Protocol):
    def alternatives(self, origin: Coordinate, destination: Coordinate) -> list[Route]: ...

    def routes_via(
        self, origin: Coordinate, vias: Sequence[Coordinate], destination: Coordinate
    ) -> list[Route]: ...

    def seconds_via(
        self, origin: Coordinate, vias: Sequence[Coordinate], destination: Coordinate
    ) -> list[float | None]: ...


@dataclass(frozen=True)
class RouteOption:
    route: Route
    name: str
    is_long_detour: bool


@dataclass(frozen=True)
class _Candidate:
    route: Route
    via: City | None = None


def find_route_options(
    origin: Coordinate,
    destination: Coordinate,
    departure: datetime,
    provider: RoutingProvider,
    map_data: MapData,
) -> list[RouteOption]:
    """Return three routes, fastest first.

    Routes that leave the country without need, or use a road closed for the winter, are replaced.
    """
    if distance_miles(origin, destination) < MIN_TRIP_MILES:
        raise NotEnoughRoutes(
            f"The origin and destination must be at least {MIN_TRIP_MILES:.0f} miles apart."
        )

    borders = map_data.borders
    start, end = borders.land_at(origin), borders.land_at(destination)

    def is_allowed(route: Route) -> bool:
        # Only trips within one unbroken land can always stay in it. Alaska, for one, cannot.
        if start is end and borders.leaves(route, start.country):
            return False
        arrival = departure + timedelta(seconds=route.seconds)
        return not uses_closed_road(route, map_data.closures, departure.date(), arrival.date())

    countries = {start.country, end.country}
    nearby = cities_beside(origin, destination, map_data.cities, countries, MAX_CITIES)
    points = points_beside(origin, destination, POINT_SHARES)
    places = [*(city.position for city in nearby), *points]
    # The copied context carries the request ID into the logs of each thread.
    with ThreadPoolExecutor(max_workers=2) as pool:
        alternatives_call = pool.submit(
            copy_context().run, provider.alternatives, origin, destination
        )
        times_call = pool.submit(
            copy_context().run, provider.seconds_via, origin, places, destination
        )
        alternatives, times = alternatives_call.result(), times_call.result()

    detours = [
        Detour(place, seconds, city)
        for place, seconds, city in zip(
            places, times, [*nearby, *(None for _ in points)], strict=True
        )
        if seconds is not None
    ]
    via_cities = [detour for detour in detours if detour.city]
    search = _Search(origin, destination, provider, alternatives, is_allowed)
    # Cities first, because a route through one has a clear name.
    search.run(via_cities, STANDARD_LIMITS)
    search.run(detours, STANDARD_LIMITS)
    search.run(detours, RELAXED_LIMITS)
    if len(search.accepted) < ROUTES_WANTED:
        raise NotEnoughRoutes(
            f"Only {len(search.accepted)} of the {ROUTES_WANTED} different routes needed exist "
            "for this trip. Try a nearby city."
        )
    return _name_options(search.accepted, nearby)


class _Search:
    def __init__(
        self,
        origin: Coordinate,
        destination: Coordinate,
        provider: RoutingProvider,
        alternatives: Sequence[Route],
        is_allowed: Callable[[Route], bool],
    ) -> None:
        self._origin = origin
        self._destination = destination
        self._provider = provider
        self._is_allowed = is_allowed
        self._tried: list[Coordinate] = []
        self._direct_miles = distance_miles(origin, destination)
        self._limits: DistinctnessLimits | None = None
        self._forbidden: list[Route] = []
        self._rejected = [
            _Candidate(route) for route in sorted(alternatives, key=lambda route: route.seconds)
        ]
        self.accepted: list[_Candidate] = []

    def run(self, detours: Sequence[Detour], limits: DistinctnessLimits) -> None:
        # New limits may let in routes already paid for. The same limits never would.
        if limits != self._limits:
            self._limits = limits
            waiting, self._rejected = self._rejected, []
            for candidate in waiting:
                self._consider(candidate, limits)

        if self._is_done():
            return
        # One more than needed, because some will turn out to be near-copies.
        wanted = ROUTES_WANTED - len(self.accepted) + 1
        chosen = self._choose(detours, limits, min(wanted, MAX_ROUTES_PER_REQUEST))
        if not chosen:
            return
        places = [detour.position for detour in chosen]
        try:
            routes = self._provider.routes_via(self._origin, places, self._destination)
        except NoRouteFound:
            return
        for detour, route in zip(chosen, routes, strict=True):
            self._consider(_Candidate(route, detour.city), limits)

    def _choose(
        self, detours: Sequence[Detour], limits: DistinctnessLimits, count: int
    ) -> list[Detour]:
        """The most promising places not tried yet, well apart from each other."""
        chosen: list[Detour] = []
        while len(chosen) < count:
            detour = best_detour(
                [detour for detour in detours if self._is_new(detour.position)],
                # Places on a forbidden route would mostly lead to it again.
                [*self._accepted_routes(), *self._forbidden],
                self._direct_miles,
                limits.max_time_ratio * self._fastest_seconds(),
            )
            if detour is None:
                break
            self._tried.append(detour.position)
            chosen.append(detour)
        return chosen

    def _is_done(self) -> bool:
        return len(self.accepted) >= ROUTES_WANTED

    def _fastest_seconds(self) -> float:
        return min((route.seconds for route in self._accepted_routes()), default=math.inf)

    def _accepted_routes(self) -> list[Route]:
        return [candidate.route for candidate in self.accepted]

    def _consider(self, candidate: _Candidate, limits: DistinctnessLimits) -> None:
        if self._is_done():
            return
        if not self._is_allowed(candidate.route):
            self._forbidden.append(candidate.route)
        elif is_distinct(candidate.route, self._accepted_routes(), self._fastest_seconds(), limits):
            self.accepted.append(candidate)
        else:
            self._rejected.append(candidate)

    def _is_new(self, place: Coordinate) -> bool:
        radius = SKIP_NEAR_TRIED_SHARE * self._direct_miles
        return all(distance_miles(place, tried) >= radius for tried in self._tried)


def _name_options(candidates: Sequence[_Candidate], cities: Sequence[City]) -> list[RouteOption]:
    ordered = sorted(candidates, key=lambda candidate: candidate.route.seconds)
    slowest_normal = STANDARD_LIMITS.max_time_ratio * ordered[0].route.seconds
    options = []
    for number, candidate in enumerate(ordered, start=1):
        route = candidate.route
        others = [other.route for other in ordered if other is not candidate]
        city = candidate.via or distinguishing_city(route, others, cities)
        options.append(
            RouteOption(
                route=route,
                name=_name(city, number),
                is_long_detour=route.seconds > slowest_normal,
            )
        )
    return options


def _name(city: City | None, number: int) -> str:
    if city:
        return f"Via {city.name}, {city.region}"
    return "Fastest route" if number == 1 else f"Route {number}"
