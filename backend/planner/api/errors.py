"""Turns every failure into the same JSON shape. See docs/backend.md."""

import logging
import math
from typing import Any

from django.http import HttpRequest, JsonResponse
from rest_framework import exceptions
from rest_framework.response import Response

from planner.api.request_id import request_id
from planner.providers.errors import (
    NoRouteFound,
    PlacesUnavailable,
    RoutingUnavailable,
    WeatherRateLimited,
    WeatherUnavailable,
)
from planner.services.route_options import NotEnoughRoutes

logger = logging.getLogger(__name__)

_OUTSIDE_FAILURES: tuple[tuple[type[Exception], str, str], ...] = (
    (WeatherUnavailable, "weather_unavailable", "The weather service is not answering."),
    (RoutingUnavailable, "routing_unavailable", "The routing service is not answering."),
    (PlacesUnavailable, "places_unavailable", "The place search is not answering."),
)


def handle_error(error: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(error, exceptions.ValidationError):
        body = _body("invalid_input", "Some values need to be corrected.")
        return Response({**body, "fields": _fields(error.detail)}, status=400)
    if isinstance(error, NoRouteFound):
        return Response(_body("no_route", str(error)), status=422)
    if isinstance(error, NotEnoughRoutes):
        return Response(_body("not_enough_routes", str(error)), status=422)
    if isinstance(error, exceptions.Throttled):
        body = _body("too_many_requests", "Too many requests. Wait a moment.", retryable=True)
        return Response(body, status=429, headers=_retry_after(getattr(error, "wait", None)))
    # Before the general weather error, because it is a kind of it.
    if isinstance(error, WeatherRateLimited):
        logger.warning("weather_rate_limited: %s", error)
        wait = error.retry_after_seconds
        body = _body("weather_rate_limited", _busy_message(wait), retryable=True)
        return Response(body, status=503, headers=_retry_after(wait))
    for kind, code, message in _OUTSIDE_FAILURES:
        if isinstance(error, kind):
            logger.warning("%s: %s", code, error)
            return Response(_body(code, message, retryable=True), status=503)
    if isinstance(error, exceptions.APIException):
        code = "invalid_input" if error.status_code == 400 else str(error.default_code)
        return Response(_body(code, str(error.detail)), status=error.status_code)
    return None  # Django logs it and calls server_error.


def not_found(request: HttpRequest, exception: Exception) -> JsonResponse:
    return JsonResponse(_body("not_found", "There is nothing at this address."), status=404)


def server_error(request: HttpRequest) -> JsonResponse:
    message = "Something went wrong on our side."
    return JsonResponse(_body("internal_error", message, retryable=True), status=500)


def _busy_message(wait_seconds: float) -> str:
    if wait_seconds <= 60:
        return "Weather data is busy. Try again in a minute."
    # A longer wait means an hourly or daily limit, which may last beyond the next attempt.
    minutes = math.ceil(wait_seconds / 60)
    return (
        "The weather service has reached its limit. "
        f"Try again in {minutes} minutes, though it may take longer."
    )


def _body(code: str, message: str, *, retryable: bool = False) -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
        "retryable": retryable,
        "request_id": request_id.get(),
    }


def _retry_after(seconds: float | None) -> dict[str, str]:
    return {} if seconds is None else {"Retry-After": str(math.ceil(seconds))}


def _fields(detail: Any, path: str = "") -> dict[str, str]:
    """The first problem of each field, with nested fields written as origin.lat."""
    if isinstance(detail, dict):
        found: dict[str, str] = {}
        for name, inner in detail.items():
            found |= _fields(inner, f"{path}.{name}" if path else str(name))
        return found
    first = detail[0] if isinstance(detail, list) else detail
    return {path: str(first)}
