"""Finds three distinct routes for a trip."""

import math
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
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

# Each attempt is one request to a service that allows one a second.
CITY_ATTEMPTS = 4
POINT_ATTEMPTS = 2
RELAXED_ATTEMPTS = 2

# Short trips may have no listed city beside them, so plain points are tried next.
POINT_SHARES = (0.2, -0.2, 0.35, -0.35)

# After a poor result, its neighbours would mostly follow the same roads.
SKIP_NEAR_TRIED_SHARE = 0.12


class NotEnoughRoutes(Exception):
    """Fewer than three distinct routes exist for this trip."""


class RoutingProvider(Protocol):
    def alternatives(self, origin: Coordinate, destination: Coordinate) -> list[Route]: ...

    def route_via(self, origin: Coordinate, via: Coordinate, destination: Coordinate) -> Route: ...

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
        raise NotEnoughRoutes("The origin and destination are too close together.")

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
    with ThreadPoolExecutor(max_workers=2) as pool:
        alternatives_call = pool.submit(provider.alternatives, origin, destination)
        times_call = pool.submit(provider.seconds_via, origin, places, destination)
        alternatives, times = alternatives_call.result(), times_call.result()

    detours = [
        Detour(place, seconds, city)
        for place, seconds, city in zip(
            places, times, [*nearby, *(None for _ in points)], strict=True
        )
        if seconds is not None
    ]
    via_cities = [detour for detour in detours if detour.city]
    via_points = [detour for detour in detours if not detour.city]
    search = _Search(origin, destination, provider, alternatives, is_allowed)
    search.run(via_cities, STANDARD_LIMITS, CITY_ATTEMPTS)
    search.run(via_points, STANDARD_LIMITS, POINT_ATTEMPTS)
    search.run(detours, RELAXED_LIMITS, RELAXED_ATTEMPTS)
    if len(search.accepted) < ROUTES_WANTED:
        raise NotEnoughRoutes(f"Found only {len(search.accepted)} distinct routes.")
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
        self._forbidden: list[Route] = []
        self._rejected = [
            _Candidate(route) for route in sorted(alternatives, key=lambda route: route.seconds)
        ]
        self.accepted: list[_Candidate] = []

    def run(self, detours: Sequence[Detour], limits: DistinctnessLimits, attempts: int) -> None:
        # Reconsider routes already paid for before asking for more.
        waiting, self._rejected = self._rejected, []
        for candidate in waiting:
            self._consider(candidate, limits)

        for _ in range(attempts):
            if self._is_done():
                return
            detour = best_detour(
                [detour for detour in detours if self._is_new(detour.position)],
                # Places on a forbidden route would mostly lead to it again.
                [*self._accepted_routes(), *self._forbidden],
                self._direct_miles,
                limits.max_time_ratio * self._fastest_seconds(),
            )
            if detour is None:
                return
            self._tried.append(detour.position)
            try:
                route = self._provider.route_via(self._origin, detour.position, self._destination)
            except NoRouteFound:
                continue
            self._consider(_Candidate(route, detour.city), limits)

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
