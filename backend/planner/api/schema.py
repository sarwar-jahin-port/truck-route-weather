"""Describes the answers, for the API reference and the frontend's types.

A test compares real answers with this description.
"""

from typing import Any

from rest_framework import serializers

from planner.api.outputs import UNKNOWN, level_name
from planner.domain.risk import Cause, RiskLevel

LEVEL_NAMES = [*(level_name(level) for level in RiskLevel), UNKNOWN]

type Schema = serializers.Serializer[Any]


class PlaceOutput(serializers.Serializer[Any]):
    name = serializers.CharField()
    lat = serializers.FloatField()
    lon = serializers.FloatField()
    time_zone = serializers.CharField(help_text="Such as America/Chicago.")


class PlacesOutput(serializers.Serializer[Any]):
    places = PlaceOutput(many=True)


class WeatherOutput(serializers.Serializer[Any]):
    wind_mph = serializers.FloatField(allow_null=True)
    gust_mph = serializers.FloatField(allow_null=True, help_text="Not used for the risk level.")
    wind_from_degrees = serializers.FloatField(allow_null=True)
    rain_inches_per_hour = serializers.FloatField(allow_null=True)
    snow_inches_per_hour = serializers.FloatField(allow_null=True)


class CheckpointOutput(serializers.Serializer[Any]):
    mile = serializers.FloatField()
    lat = serializers.FloatField()
    lon = serializers.FloatField()
    eta = serializers.DateTimeField()
    eta_local = serializers.DateTimeField(help_text="The same moment on the clocks there.")
    time_zone = serializers.CharField()
    weather = WeatherOutput()
    level = serializers.ChoiceField(choices=LEVEL_NAMES)
    causes = serializers.ListField(
        child=serializers.ChoiceField(choices=[cause.value for cause in Cause])
    )
    load_raised_level = serializers.BooleanField()


class MilesByLevelOutput(serializers.Serializer[Any]):
    low = serializers.FloatField()
    moderate = serializers.FloatField()
    high = serializers.FloatField()
    severe = serializers.FloatField()
    no_travel = serializers.FloatField()
    unknown = serializers.FloatField()


class PairField(serializers.ListField):
    """Longitude, then latitude."""

    child = serializers.FloatField()

    def __init__(self, **options: Any) -> None:
        super().__init__(min_length=2, max_length=2, **options)


class RouteOutput(serializers.Serializer[Any]):
    id = serializers.CharField()
    rank = serializers.IntegerField(help_text="1 is best.")
    name = serializers.CharField()
    is_long_detour = serializers.BooleanField()
    distance_miles = serializers.FloatField()
    duration_seconds = serializers.IntegerField()
    arrival = serializers.DateTimeField()
    miles_by_level = MilesByLevelOutput()
    average_risk = serializers.FloatField(allow_null=True, help_text="0 is Low, 4 is No Travel.")
    line = serializers.ListField(child=PairField(), help_text="Longitude and latitude pairs.")
    checkpoints = CheckpointOutput(many=True)


class RecommendationOutput(serializers.Serializer[Any]):
    route_id = serializers.CharField(allow_null=True, help_text="null if no route is safe.")
    reasons = serializers.ListField(child=serializers.CharField())


class DepartureOutput(serializers.Serializer[Any]):
    departure = serializers.DateTimeField()
    departure_local = serializers.CharField(
        help_text="On the clocks at the origin. Plan the trip with this value for the details."
    )
    arrival = serializers.DateTimeField()
    route_id = serializers.CharField(help_text="The best route at this time, even if it is unsafe.")
    worst_level = serializers.ChoiceField(
        choices=LEVEL_NAMES, help_text="On that route. unknown if part of the forecast is missing."
    )
    miles_by_level = MilesByLevelOutput()


class DeparturesOutput(serializers.Serializer[Any]):
    options = DepartureOutput(
        many=True,
        help_text="The chosen departure, then each of the next 48 hours that can be planned.",
    )
    first_without_severe = serializers.IntegerField(
        allow_null=True,
        help_text="Position of the first option without Severe, No Travel or Unknown miles.",
    )
    lowest_risk = serializers.IntegerField(
        help_text="Position of the option with the fewest dangerous miles, the earliest if equal."
    )


class HourlyField(serializers.ListField):
    """One row for each hour, with one value for each cell."""

    def __init__(self, **options: Any) -> None:
        value = serializers.FloatField(allow_null=True)
        super().__init__(child=serializers.ListField(child=value), **options)


class HeatmapOutput(serializers.Serializer[Any]):
    cell_degrees = serializers.FloatField()
    cells = serializers.ListField(child=PairField(), help_text="Centres, longitude first.")
    hours = serializers.ListField(
        child=serializers.DateTimeField(), help_text="The departure and the next 48 hours."
    )
    level = HourlyField(help_text="Position in legend.levels.")
    wind_mph = HourlyField()
    wind_from_degrees = HourlyField()
    rain_inches_per_hour = HourlyField()
    snow_inches_per_hour = HourlyField()


class ThresholdsOutput(serializers.Serializer[Any]):
    moderate = serializers.FloatField()
    high = serializers.FloatField()
    severe = serializers.FloatField()
    no_travel = serializers.FloatField()
    no_travel_at_limit = serializers.BooleanField(
        help_text="Whether the limit itself is No Travel, or only values above it."
    )


class LoadRuleOutput(serializers.Serializer[Any]):
    min_wind_mph = serializers.FloatField()
    over_lb = serializers.FloatField()
    level = serializers.ChoiceField(choices=LEVEL_NAMES)


class LegendOutput(serializers.Serializer[Any]):
    levels = serializers.ListField(child=serializers.CharField())
    wind_mph = ThresholdsOutput()
    rain_inches_per_hour = ThresholdsOutput()
    snow_inches_per_hour = ThresholdsOutput()
    load_rules = LoadRuleOutput(many=True)


class ForecastStateOutput(serializers.Serializer[Any]):
    is_stale = serializers.BooleanField()
    fetched_at = serializers.DateTimeField()
    grid_degrees = serializers.FloatField(help_text="Size of the area that shares a forecast.")


class PlanOutput(serializers.Serializer[Any]):
    origin = PlaceOutput()
    destination = PlaceOutput()
    routes = RouteOutput(many=True, help_text="Best first.")
    recommendation = RecommendationOutput()
    departures = DeparturesOutput()
    heatmap = HeatmapOutput()
    legend = LegendOutput()
    weather = ForecastStateOutput()


class ErrorOutput(serializers.Serializer[Any]):
    code = serializers.CharField()
    message = serializers.CharField()
    retryable = serializers.BooleanField()
    request_id = serializers.CharField()
    fields = serializers.DictField(  # type: ignore[assignment]
        child=serializers.CharField(), required=False, help_text="Only for invalid_input."
    )


class HealthOutput(serializers.Serializer[Any]):
    status = serializers.CharField()
