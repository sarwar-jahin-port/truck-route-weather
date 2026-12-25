from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from planner.api import schema
from planner.api.dependencies import place_search, trip_planner
from planner.api.inputs import PlaceQuery, TripInput
from planner.api.outputs import place_json, plan_json


class HealthView(APIView):
    """Report that the API is running, without calling outside services."""

    @extend_schema(responses=schema.HealthOutput)
    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


class PlacesView(APIView):
    """Find places by name or address."""

    throttle_scope = "places"

    @extend_schema(
        parameters=[PlaceQuery],
        responses={
            200: schema.PlacesOutput,
            **dict.fromkeys((400, 429, 503), schema.ErrorOutput),
        },
    )
    def get(self, request: Request) -> Response:
        query = PlaceQuery(data=request.query_params)
        query.is_valid(raise_exception=True)
        places = place_search().search(query.validated_data["q"])
        return Response({"places": [place_json(place) for place in places]})


class PlanTripView(APIView):
    """Compare three routes using the weather expected on arrival at each point."""

    throttle_scope = "plan"

    @extend_schema(
        request=TripInput,
        responses={
            200: schema.PlanOutput,
            **dict.fromkeys((400, 422, 429, 503), schema.ErrorOutput),
        },
    )
    def post(self, request: Request) -> Response:
        trip = TripInput(data=request.data)
        trip.is_valid(raise_exception=True)
        plan = trip_planner().plan(trip.to_trip())
        data = trip.validated_data
        return Response(plan_json(plan, data["origin"], data["destination"]))
