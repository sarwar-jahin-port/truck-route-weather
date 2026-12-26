"""Turns a plan into JSON. planner/api/schema.py describes the result."""

from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from planner.domain.departures import (
    Departure,
    first_without_severe,
    lowest_risk,
    worst_level,
)
from planner.domain.geo import Coordinate
from planner.domain.ranking import RiskSummary
from planner.domain.risk import (
    LOAD_RULES,
    RAIN_INCHES_PER_HOUR,
    SNOW_INCHES_PER_HOUR,
    WIND_MPH,
    Cause,
    RiskLevel,
    Thresholds,
)
from planner.providers.places import Place
from planner.providers.time_zones import time_zone_at
from planner.services.trip_planner import CheckpointReport, Heatmap, PlannedRoute, TripPlan

UNKNOWN = "unknown"


def level_name(level: RiskLevel | None) -> str:
    return UNKNOWN if level is None else level.name.lower()


def place_json(place: Place) -> dict[str, Any]:
    return {
        "name": place.name,
        **_position(place.position),
        "time_zone": time_zone_at(place.position).key,
    }


def plan_json(plan: TripPlan, origin: Mapping[str, Any], destination: Mapping[str, Any]) -> Any:
    recommendation = plan.recommendation
    start = _place(origin)
    return {
        "origin": place_json(start),
        "destination": place_json(_place(destination)),
        "routes": [_route(route, rank) for rank, route in enumerate(plan.routes, start=1)],
        "recommendation": {
            "route_id": recommendation.route.id if recommendation.route else None,
            "reasons": list(recommendation.reasons),
        },
        "departures": {
            "options": [
                _departure(departure, time_zone_at(start.position)) for departure in plan.departures
            ],
            "first_without_severe": first_without_severe(plan.departures),
            "lowest_risk": lowest_risk(plan.departures),
        },
        "heatmap": _heatmap(plan.heatmap),
        "legend": legend_json(),
        "weather": {
            "is_stale": plan.weather_is_stale,
            "fetched_at": _utc(plan.weather_fetched_at),
            "grid_degrees": plan.weather_grid.degrees,
        },
    }


def legend_json() -> dict[str, Any]:
    def limits(thresholds: Thresholds) -> dict[str, Any]:
        return {
            "moderate": thresholds.moderate,
            "high": thresholds.high,
            "severe": thresholds.severe,
            "no_travel": thresholds.no_travel,
            "no_travel_at_limit": thresholds.no_travel_at_limit,
        }

    return {
        "levels": [level_name(level) for level in RiskLevel],
        "wind_mph": limits(WIND_MPH),
        "rain_inches_per_hour": limits(RAIN_INCHES_PER_HOUR),
        "snow_inches_per_hour": limits(SNOW_INCHES_PER_HOUR),
        "load_rules": [
            {
                "min_wind_mph": rule.min_wind_mph,
                "over_lb": rule.over_lb,
                "level": level_name(rule.level),
            }
            for rule in LOAD_RULES
        ],
    }


def _route(planned: PlannedRoute, rank: int) -> dict[str, Any]:
    route, risk = planned.option.route, planned.scored.risk
    return {
        "id": planned.scored.id,
        "rank": rank,
        "name": planned.option.name,
        "is_long_detour": planned.option.is_long_detour,
        "distance_miles": round(route.miles, 1),
        "duration_seconds": round(route.seconds),
        "arrival": _utc(planned.checkpoints[-1].checkpoint.eta),
        "miles_by_level": _miles_by_level(risk),
        "average_risk": None if risk.average_risk is None else round(risk.average_risk, 2),
        # GeoJSON order: longitude first.
        "line": [[round(point.lon, 5), round(point.lat, 5)] for point in route.drawing],
        "checkpoints": [_checkpoint(report) for report in planned.checkpoints],
    }


def _departure(departure: Departure, zone: ZoneInfo) -> dict[str, Any]:
    return {
        "departure": _utc(departure.time),
        "departure_local": departure.time.astimezone(zone).replace(tzinfo=None).isoformat(),
        "arrival": _utc(departure.arrival),
        "route_id": departure.route.id,
        "worst_level": level_name(worst_level(departure.route.risk)),
        "miles_by_level": _miles_by_level(departure.route.risk),
    }


def _miles_by_level(risk: RiskSummary) -> dict[str, float]:
    return {
        **{level_name(level): round(miles, 1) for level, miles in risk.miles_by_level.items()},
        UNKNOWN: round(risk.unknown_miles, 1),
    }


def _checkpoint(report: CheckpointReport) -> dict[str, Any]:
    checkpoint, weather, risk = report.checkpoint, report.weather, report.risk
    zone = time_zone_at(checkpoint.position)
    return {
        "mile": round(checkpoint.mile, 1),
        **_position(checkpoint.position),
        "eta": _utc(checkpoint.eta),
        "eta_local": checkpoint.eta.astimezone(zone).isoformat(timespec="minutes"),
        "time_zone": zone.key,
        "weather": {
            "wind_mph": weather.scored.wind_mph,
            "gust_mph": weather.gust_mph,
            "wind_from_degrees": weather.wind_from_degrees,
            "rain_inches_per_hour": weather.scored.rain_inches_per_hour,
            "snow_inches_per_hour": weather.scored.snow_inches_per_hour,
        },
        "level": level_name(risk.level),
        "causes": [cause.value for cause in risk.causes],
        "load_raised_level": Cause.LOAD in risk.causes,
    }


def _heatmap(heatmap: Heatmap) -> dict[str, Any]:
    def table[Item](
        rows: Sequence[Sequence[Item]], value: Callable[[Item], Any]
    ) -> list[list[Any]]:
        return [[value(item) for item in row] for row in rows]

    weather = [hour.weather for hour in heatmap.hours]
    return {
        "cell_degrees": heatmap.grid.degrees,
        "cells": [[cell.lon, cell.lat] for cell in heatmap.cells],
        "hours": [_utc(hour.time) for hour in heatmap.hours],
        # One row for each hour, one value for each cell. null is Unknown.
        "level": table(
            [hour.risk for hour in heatmap.hours],
            lambda risk: None if risk.level is None else int(risk.level),
        ),
        "wind_mph": table(weather, lambda arrival: arrival.scored.wind_mph),
        "wind_from_degrees": table(weather, lambda arrival: arrival.wind_from_degrees),
        "rain_inches_per_hour": table(weather, lambda arrival: arrival.scored.rain_inches_per_hour),
        "snow_inches_per_hour": table(weather, lambda arrival: arrival.scored.snow_inches_per_hour),
    }


def _place(data: Mapping[str, Any]) -> Place:
    return Place(data["name"], Coordinate(data["lat"], data["lon"]))


def _position(place: Coordinate) -> dict[str, float]:
    return {"lat": round(place.lat, 5), "lon": round(place.lon, 5)}


def _utc(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
