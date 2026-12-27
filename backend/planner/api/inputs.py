"""Checks what the user sends."""

import math
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ParseError
from rest_framework.parsers import JSONParser

from planner.domain.checkpoints import CHECKPOINT_INTERVALS_MILES
from planner.domain.geo import Coordinate
from planner.providers.time_zones import time_zone_at
from planner.services.trip_planner import TripRequest

MAX_BODY_BYTES = 10_000
MAX_LOAD_LB = 80_000
MAX_DAYS_AHEAD = 7
HOURS_TO_COMPARE = 48
# Time passes between opening the form and sending it.
PAST_ALLOWED = timedelta(minutes=10)


class SmallJSONParser(JSONParser):
    def parse(
        self,
        stream: Any,
        media_type: str | None = None,
        parser_context: Mapping[str, Any] | None = None,
    ) -> Any:
        request = (parser_context or {}).get("request")
        if request and int(request.META.get("CONTENT_LENGTH") or 0) > MAX_BODY_BYTES:
            raise ParseError("The request is too large.")
        return super().parse(stream, media_type, parser_context)


class DegreesField(serializers.FloatField):
    def to_internal_value(self, data: Any) -> float:
        value = super().to_internal_value(data)
        if not math.isfinite(value):  # NaN would pass the minimum and maximum checks.
            self.fail("invalid")
        return value


class PlaceInput(serializers.Serializer[Any]):
    name = serializers.CharField(max_length=200)
    lat = DegreesField(min_value=-90, max_value=90)
    lon = DegreesField(min_value=-180, max_value=180)


class LocalTimeField(serializers.CharField):
    """A date and time without a time zone."""

    def to_internal_value(self, data: Any) -> datetime:  # type: ignore[override]
        try:
            value = datetime.fromisoformat(super().to_internal_value(data))
        except ValueError:
            value = None
        if value is None or value.tzinfo is not None:
            raise serializers.ValidationError(
                "Use the local date and time at the origin, such as 2026-12-27T06:00."
            )
        return value


class TripInput(serializers.Serializer[Any]):
    origin = PlaceInput()
    destination = PlaceInput()
    departure_local = LocalTimeField(
        help_text="Date and time at the origin, without a time zone. Up to 7 days ahead."
    )
    load_weight_lb = serializers.IntegerField(min_value=0, max_value=MAX_LOAD_LB)
    checkpoint_interval_miles = serializers.ChoiceField(
        choices=CHECKPOINT_INTERVALS_MILES, default=25
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        origin = attrs["origin"]
        zone = time_zone_at(Coordinate(origin["lat"], origin["lon"]))
        local: datetime = attrs["departure_local"]
        # When clocks go back, a time happens twice. This takes the first.
        departure = local.replace(tzinfo=zone, fold=0).astimezone(UTC)

        problem = None
        if departure.astimezone(zone).replace(tzinfo=None, fold=0) != local:
            problem = "This time is skipped at the origin, because clocks move forward that day."
        elif departure < timezone.now() - PAST_ALLOWED:
            problem = "This time has already passed at the origin."
        elif departure > timezone.now() + timedelta(days=MAX_DAYS_AHEAD):
            problem = f"Choose a time within the next {MAX_DAYS_AHEAD} days."
        if problem:
            raise serializers.ValidationError({"departure_local": problem})
        return {**attrs, "departure": departure, "later": later_departures(departure, zone)}

    def to_trip(self) -> TripRequest:
        data = self.validated_data
        return TripRequest(
            origin=_coordinate(data["origin"]),
            destination=_coordinate(data["destination"]),
            departure=data["departure"],
            load_lb=data["load_weight_lb"],
            checkpoint_interval_miles=data["checkpoint_interval_miles"],
            later_departures=data["later"],
        )


class PlaceQuery(serializers.Serializer[Any]):
    q = serializers.CharField(min_length=2, max_length=200, help_text="Part of a name or address.")


def later_departures(departure: datetime, zone: ZoneInfo) -> tuple[datetime, ...]:
    """Each of the next hours that could also be chosen in the form."""
    last = timezone.now() + timedelta(days=MAX_DAYS_AHEAD)
    times = (departure + timedelta(hours=hour) for hour in range(1, HOURS_TO_COMPARE + 1))
    # When clocks go back, the second of two equal times cannot be entered.
    return tuple(time for time in times if time <= last and not time.astimezone(zone).fold)


def _coordinate(place: dict[str, Any]) -> Coordinate:
    # Four decimals is about 30 feet. Rounding lets repeated trips use the cache.
    return Coordinate(round(place["lat"], 4), round(place["lon"], 4))
