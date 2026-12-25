"""Plans a trip: routes, weather on arrival, risk, and the best choice."""

import logging
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from planner.domain.checkpoints import Checkpoint, place_checkpoints
from planner.domain.forecast import ArrivalWeather
from planner.domain.geo import Coordinate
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

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class TripRequest:
    origin: Coordinate
    destination: Coordinate
    departure: datetime
    load_lb: float
    checkpoint_interval_miles: int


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
    heatmap: Heatmap
    weather_grid: Grid
    weather_fetched_at: datetime
    weather_is_stale: bool


# Routes depend on the day, because some roads close for the winter.
type _RouteKey = tuple[Coordinate, Coordinate, date]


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
        key = (trip.origin, trip.destination, trip.departure.date())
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
