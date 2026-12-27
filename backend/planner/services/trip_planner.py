"""Plans a trip: routes, weather on arrival, risk, and the best choice."""

import logging
import math
import threading
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from planner.domain.checkpoints import Checkpoint, place_checkpoints
from planner.domain.departures import Departure
from planner.domain.forecast import ArrivalWeather
from planner.domain.geo import Coordinate, distance_miles
from planner.domain.grid import Grid, corridor, grid_for
from planner.domain.heatmap import HeatmapHour, heatmap_hours
from planner.domain.ranking import Recommendation, ScoredRoute, rank, recommend, summarize
from planner.domain.risk import Risk, assess
from planner.providers.map_data import MapData
from planner.services.forecast_store import ForecastSet, ForecastStore
from planner.services.route_options import RouteOption, RoutingProvider, find_route_options
from planner.services.timed_cache import TimedCache

KEEP_ROUTES_FOR = timedelta(hours=24)
MAX_KEPT_POINTS = 500_000  # About 100 MB, or some 30 trips of 1,000 miles.
# Heatmap cells are at least 25 miles wide.
CORRIDOR_SAMPLE_MILES = 5
# Generous limits on where and how long a trip can go, compared with a straight line. They decide
# which winter closures could matter to it.
MAX_DETOUR = 2.0
MIN_DETOUR_MILES = 100
SLOWEST_AVERAGE_MPH = 40

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class TripRequest:
    origin: Coordinate
    destination: Coordinate
    departure: datetime
    load_lb: float
    checkpoint_interval_miles: int
    later_departures: tuple[datetime, ...] = ()
    """Other times to compare with the chosen one."""


@dataclass(frozen=True, slots=True)
class CheckpointReport:
    checkpoint: Checkpoint
    weather: ArrivalWeather
    risk: Risk


@dataclass(frozen=True, slots=True)
class PlannedRoute:
    scored: ScoredRoute
    option: RouteOption
    checkpoints: tuple[CheckpointReport, ...]


@dataclass(frozen=True, slots=True)
class Heatmap:
    grid: Grid
    cells: Sequence[Coordinate]
    hours: Sequence[HeatmapHour]


@dataclass(frozen=True, slots=True)
class TripPlan:
    routes: tuple[PlannedRoute, ...]
    """Best first."""
    recommendation: Recommendation
    departures: tuple[Departure, ...]
    """The chosen time first, then later ones."""
    heatmap: Heatmap
    weather_grid: Grid
    weather_fetched_at: datetime
    weather_is_stale: bool


# The roads within reach that are closed on each day of the trip.
type _Closures = tuple[frozenset[str], ...]
type _RouteKey = tuple[Coordinate, Coordinate, _Closures]


class TripPlanner:
    def __init__(
        self, routing: RoutingProvider, forecasts: ForecastStore, map_data: MapData
    ) -> None:
        self._routing = routing
        self._forecasts = forecasts
        self._map_data = map_data
        self._routes = TimedCache[_RouteKey, list[RouteOption]](
            KEEP_ROUTES_FOR,
            MAX_KEPT_POINTS,
            size_of=lambda options: sum(len(option.route.points) for option in options),
        )
        # One search at a time. The routing service allows one request a second for everyone
        # together, so searches side by side would only slow each other down.
        self._searching = threading.Lock()

    def plan(self, trip: TripRequest) -> TripPlan:
        options = self._find_routes(trip)
        placed = [
            place_checkpoints(option.route, trip.departure, trip.checkpoint_interval_miles)
            for option in options
        ]
        grid = grid_for(checkpoint.position for checkpoints in placed for checkpoint in checkpoints)
        heat_grid, heat_cells = corridor(
            point
            for option in options
            for point in option.route.mile_points[::CORRIDOR_SAMPLE_MILES]
        )
        cells = [
            grid.cell(checkpoint.position) for checkpoints in placed for checkpoint in checkpoints
        ]
        forecasts = self._forecasts.get([*cells, *heat_cells])

        routes = {}
        for number, (option, checkpoints) in enumerate(zip(options, placed, strict=True), start=1):
            route = _score(f"route-{number}", option, checkpoints, forecasts, grid, trip.load_lb)
            routes[route.scored.id] = route
        ranked = rank(route.scored for route in routes.values())
        return TripPlan(
            routes=tuple(routes[scored.id] for scored in ranked),
            recommendation=recommend(ranked),
            departures=self._compare_departures(trip, tuple(routes.values()), forecasts, grid),
            heatmap=Heatmap(
                heat_grid,
                heat_cells,
                heatmap_hours(heat_cells, forecasts.by_cell, trip.departure, trip.load_lb),
            ),
            weather_grid=grid,
            weather_fetched_at=forecasts.fetched_at,
            weather_is_stale=forecasts.is_stale,
        )

    def _find_routes(self, trip: TripRequest) -> list[RouteOption]:
        key = (trip.origin, trip.destination, self._closures(trip, trip.departure))
        if options := self._routes.get(key):
            logger.info("Routes came from the cache.")
            return options
        with self._searching:
            # Another request may have found them while this one waited.
            options = self._routes.get(key)
            if not options:
                options = find_route_options(
                    trip.origin, trip.destination, trip.departure, self._routing, self._map_data
                )
                self._routes.put(key, options)
        return options

    def _closures(self, trip: TripRequest, departure: datetime) -> _Closures:
        """Departures with the same closures have the same routes."""
        start, end = trip.origin, trip.destination
        straight = distance_miles(start, end)
        longest = max(straight * MAX_DETOUR, straight + MIN_DETOUR_MILES)
        near = [
            road
            for road in self._map_data.closures
            if distance_miles(start, road.position) + distance_miles(road.position, end) <= longest
        ]
        days = math.ceil(longest / SLOWEST_AVERAGE_MPH / 24)
        return tuple(
            frozenset(road.name for road in near if road.is_closed_on(day))
            for day in (departure.date() + timedelta(days=later) for later in range(days + 1))
        )

    def _compare_departures(
        self, trip: TripRequest, routes: Sequence[PlannedRoute], forecasts: ForecastSet, grid: Grid
    ) -> tuple[Departure, ...]:
        """The best route at each time, exactly as if the trip were planned for that time."""
        closures = self._closures(trip, trip.departure)
        times = [trip.departure]
        times += [time for time in trip.later_departures if self._closures(trip, time) == closures]

        # A later start moves every arrival by the same time, so nothing else is worked out again.
        roads = [
            (
                route.scored,
                [
                    (
                        report.checkpoint.represents_miles,
                        report.checkpoint.eta,
                        forecasts.by_cell[grid.cell(report.checkpoint.position)],
                    )
                    for report in route.checkpoints
                ],
            )
            for route in routes
        ]
        departures = []
        for time in times:
            wait = time - trip.departure
            scored = [
                replace(
                    route,
                    risk=summarize(
                        (miles, assess(forecast.at(eta + wait).scored, trip.load_lb).level)
                        for miles, eta, forecast in stretches
                    ),
                )
                for route, stretches in roads
            ]
            best = rank(scored)[0]
            arrival = next(etas[-1][1] for route, etas in roads if route.id == best.id) + wait
            departures.append(Departure(time, arrival, best))
        return tuple(departures)


def _score(
    route_id: str,
    option: RouteOption,
    checkpoints: Sequence[Checkpoint],
    forecasts: ForecastSet,
    grid: Grid,
    load_lb: float,
) -> PlannedRoute:
    reports = []
    for checkpoint in checkpoints:
        weather = forecasts.by_cell[grid.cell(checkpoint.position)].at(checkpoint.eta)
        reports.append(CheckpointReport(checkpoint, weather, assess(weather.scored, load_lb)))
    summary = summarize(
        (report.checkpoint.represents_miles, report.risk.level) for report in reports
    )
    scored = ScoredRoute(route_id, option.name, option.route.seconds, summary)
    return PlannedRoute(scored, option, tuple(reports))
