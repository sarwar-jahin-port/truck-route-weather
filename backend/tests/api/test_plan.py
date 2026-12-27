import copy
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import jsonschema
import pytest
from django.utils import timezone
from drf_spectacular.generators import SchemaGenerator
from rest_framework.test import APIClient

from planner.api.inputs import later_departures
from tests.fakes import FakeWeather

URL = "/api/trips/plan"


def plan(client: APIClient, trip: dict[str, Any]) -> Any:
    response = client.post(URL, trip, format="json")
    assert response.status_code == 200, response.content
    return response.json()


def check_against_reference(body: Any, name: str) -> None:
    """The reference must describe every field, and only fields that exist."""
    schema = copy.deepcopy(SchemaGenerator().get_schema(public=True))  # type: ignore[no-untyped-call]
    for part in schema["components"]["schemas"].values():
        if "properties" in part:
            part["additionalProperties"] = False
    jsonschema.validate(body, {**schema, "$ref": f"#/components/schemas/{name}"})


def test_the_whole_answer_matches_the_reference(api_client: APIClient, trip: Any) -> None:
    check_against_reference(plan(api_client, trip), "PlanOutput")


def test_missing_weather_is_unknown_and_still_matches_the_reference(
    api_client: APIClient, trip: Any, weather: FakeWeather
) -> None:
    weather.wind_at = lambda place: None
    body = plan(api_client, trip)

    check_against_reference(body, "PlanOutput")
    assert body["routes"][0]["checkpoints"][0]["level"] == "unknown"
    assert body["routes"][0]["average_risk"] is None
    assert body["heatmap"]["level"][0][0] is None
    assert body["recommendation"]["route_id"] is None


def test_routes_are_ranked_and_the_recommendation_names_one(
    api_client: APIClient, trip: Any
) -> None:
    body = plan(api_client, trip)

    assert [route["rank"] for route in body["routes"]] == [1, 2, 3]
    assert body["recommendation"]["route_id"] == body["routes"][0]["id"]
    assert body["recommendation"]["reasons"]
    for route in body["routes"]:
        assert sum(route["miles_by_level"].values()) == pytest.approx(
            route["distance_miles"], abs=0.5
        )
        assert route["arrival"] == route["checkpoints"][-1]["eta"]
        assert route["line"][0] == [-100, 40]


def test_checkpoints_show_the_clock_at_each_place(api_client: APIClient, trip: Any) -> None:
    # Mountain Time ends between Denver's longitude and this trip's.
    trip["origin"] |= {"lat": 39.74, "lon": -104.99}
    body = plan(api_client, trip)

    assert body["origin"]["time_zone"] == "America/Denver"
    first = body["routes"][0]["checkpoints"][0]
    local = datetime.fromisoformat(trip["departure_local"]).replace(
        tzinfo=ZoneInfo("America/Denver")
    )
    assert datetime.fromisoformat(first["eta"]) == local
    # The stand-in routes start in Nebraska, one hour later on the clock.
    assert first["time_zone"] == "America/Chicago"
    assert "T07:00" in first["eta_local"]


def test_a_load_rule_is_marked(api_client: APIClient, trip: Any, weather: FakeWeather) -> None:
    weather.wind_at = lambda place: 36.0
    light, heavy = (
        plan(api_client, {**trip, "load_weight_lb": load})["routes"][0]["checkpoints"][0]
        for load in (10_000, 75_000)
    )

    assert not light["load_raised_level"]
    assert heavy["load_raised_level"]
    assert "load" in heavy["causes"]


def test_heatmap_tables_have_a_value_for_every_hour_and_cell(
    api_client: APIClient, trip: Any
) -> None:
    heatmap = plan(api_client, trip)["heatmap"]

    assert len(heatmap["hours"]) == 49
    for name in (
        "level", "wind_mph", "wind_from_degrees", "rain_inches_per_hour", "snow_inches_per_hour",
    ):  # fmt: skip
        assert len(heatmap[name]) == 49
        assert {len(row) for row in heatmap[name]} == {len(heatmap["cells"])}


def test_each_departure_can_be_planned_and_gives_the_same_result(
    api_client: APIClient, trip: Any, weather: FakeWeather
) -> None:
    weather.extra_wind = lambda place, hour: 50.0 if hour < 40 else 0.0
    body = plan(api_client, trip)
    options = body["departures"]["options"]

    assert len(options) == 49
    assert options[0]["departure"] == body["heatmap"]["hours"][0]
    better = options[body["departures"]["first_without_severe"]]
    assert body["recommendation"]["route_id"] is None
    assert better["worst_level"] == "low"

    again = plan(api_client, {**trip, "departure_local": better["departure_local"]})
    best = again["routes"][0]
    assert again["heatmap"]["hours"][0] == better["departure"]
    assert again["recommendation"]["route_id"] == better["route_id"] == best["id"]
    assert best["miles_by_level"] == better["miles_by_level"]
    assert best["arrival"] == better["arrival"]


def test_departures_stop_where_the_form_does(api_client: APIClient, trip: Any) -> None:
    zone = ZoneInfo("America/Chicago")
    leaving = datetime.now(zone) + timedelta(days=6, hours=20, minutes=1)
    trip["departure_local"] = leaving.replace(tzinfo=None).isoformat()

    assert len(plan(api_client, trip)["departures"]["options"]) == 4


def test_an_hour_that_happens_twice_is_offered_once(monkeypatch: pytest.MonkeyPatch) -> None:
    zone = ZoneInfo("America/Chicago")
    # Clocks go back at 2:00 on 1 November 2026.
    departure = datetime(2026, 10, 31, 23, tzinfo=zone).astimezone(UTC)
    monkeypatch.setattr(timezone, "now", lambda: departure)

    later = later_departures(departure, zone)

    assert [time.astimezone(zone).hour for time in later[:3]] == [0, 1, 2]
    assert len(later) == 47


def test_the_legend_uses_the_level_order(api_client: APIClient, trip: Any) -> None:
    legend = plan(api_client, trip)["legend"]

    assert legend["levels"] == ["low", "moderate", "high", "severe", "no_travel"]
    assert legend["load_rules"]


def test_answers_are_compressed(api_client: APIClient, trip: Any) -> None:
    response = api_client.post(URL, trip, format="json", headers={"Accept-Encoding": "gzip"})

    assert response["Content-Encoding"] == "gzip"
