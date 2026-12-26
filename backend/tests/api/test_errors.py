from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from pytest_django.fixtures import Settings
from rest_framework.test import APIClient

from planner.providers.errors import (
    NoRouteFound,
    RoutingUnavailable,
    WeatherRateLimited,
    WeatherUnavailable,
)
from tests.fakes import FAST, FakeRouting, FakeWeather

URL = "/api/trips/plan"


def post(client: APIClient, trip: Any) -> Any:
    return client.post(URL, trip, format="json")


def check(response: Any, status: int, code: str, *, retryable: bool = False) -> None:
    body = response.json()
    assert (response.status_code, body["code"]) == (status, code)
    assert body["retryable"] is retryable
    assert body["message"]
    assert body["request_id"] == response["X-Request-ID"]


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"origin": {"name": "A", "lat": 91, "lon": 0}}, "origin.lat"),
        ({"origin": {"name": "A", "lat": "nan", "lon": 0}}, "origin.lat"),
        ({"destination": {"name": "A", "lat": 40}}, "destination.lon"),
        ({"destination": None}, "destination"),
        ({"load_weight_lb": 80_001}, "load_weight_lb"),
        ({"load_weight_lb": -1}, "load_weight_lb"),
        ({"checkpoint_interval_miles": 5}, "checkpoint_interval_miles"),
        ({"departure_local": "tomorrow"}, "departure_local"),
        ({"departure_local": "2026-12-27T06:00Z"}, "departure_local"),
        ({"departure_local": "2020-01-01T06:00"}, "departure_local"),
        ({"departure_local": "2099-01-01T06:00"}, "departure_local"),
    ],
)
def test_invalid_input_names_the_field(
    api_client: APIClient, trip: Any, routing: FakeRouting, change: dict[str, Any], field: str
) -> None:
    response = post(api_client, {**trip, **change})

    check(response, 400, "invalid_input")
    assert list(response.json()["fields"]) == [field]
    assert routing.searches == 0


@pytest.mark.parametrize("body", ["{", "[]", '"text"', '{"origin": "' + "x" * 10_000 + '"}'])
def test_a_malformed_body_is_invalid_input(api_client: APIClient, body: str) -> None:
    check(api_client.post(URL, body, content_type="application/json"), 400, "invalid_input")


def at(monkeypatch: pytest.MonkeyPatch, now: datetime) -> None:
    monkeypatch.setattr("planner.api.inputs.timezone.now", lambda: now)


def test_a_time_skipped_by_the_clock_change_is_refused(
    api_client: APIClient, trip: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    at(monkeypatch, datetime(2027, 3, 13, tzinfo=UTC))
    response = post(api_client, {**trip, "departure_local": "2027-03-14T02:30"})

    check(response, 400, "invalid_input")
    assert "skipped" in response.json()["fields"]["departure_local"]


def test_a_time_that_happens_twice_means_the_first(
    api_client: APIClient, trip: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    at(monkeypatch, datetime(2026, 10, 31, tzinfo=UTC))
    body = post(api_client, {**trip, "departure_local": "2026-11-01T01:30"}).json()

    # 01:30 Central Daylight Time, not 07:30 UTC, which is the second 01:30.
    assert body["heatmap"]["hours"][0] == "2026-11-01T06:30:00Z"


@pytest.mark.parametrize(("minutes", "status"), [(9, 200), (12, 400)])
def test_a_departure_a_few_minutes_ago_still_counts_as_now(
    api_client: APIClient, trip: Any, monkeypatch: pytest.MonkeyPatch, minutes: int, status: int
) -> None:
    # 06:00 in the trip is 12:00 UTC in winter.
    at(monkeypatch, datetime(2026, 12, 27, 12, tzinfo=UTC) + timedelta(minutes=minutes))

    assert post(api_client, {**trip, "departure_local": "2026-12-27T06:00"}).status_code == status


def test_no_route(api_client: APIClient, trip: Any, routing: FakeRouting) -> None:
    routing.error = NoRouteFound("No road connects these places.")

    check(post(api_client, trip), 422, "no_route")


def test_not_enough_routes(api_client: APIClient, trip: Any, routing: FakeRouting) -> None:
    routing.routes = [FAST]

    check(post(api_client, trip), 422, "not_enough_routes")


def test_routing_unavailable(api_client: APIClient, trip: Any, routing: FakeRouting) -> None:
    routing.error = RoutingUnavailable("secret detail")
    response = post(api_client, trip)

    check(response, 503, "routing_unavailable", retryable=True)
    assert "secret detail" not in response.text


def test_weather_unavailable(api_client: APIClient, trip: Any, weather: FakeWeather) -> None:
    weather.error = WeatherUnavailable("down")

    check(post(api_client, trip), 503, "weather_unavailable", retryable=True)


@pytest.mark.parametrize(
    ("wait", "header", "advice"),
    [
        (41.2, "42", "in a minute"),
        (60, "60", "in a minute"),
        (61, "61", "in 2 minutes"),
        (300, "300", "in 5 minutes, though it may take longer"),
    ],
)
def test_weather_rate_limited(
    api_client: APIClient, trip: Any, weather: FakeWeather, wait: float, header: str, advice: str
) -> None:
    weather.error = WeatherRateLimited(wait)
    response = post(api_client, trip)

    check(response, 503, "weather_rate_limited", retryable=True)
    assert response["Retry-After"] == header
    assert advice in response.json()["message"]


def test_too_many_requests(api_client: APIClient) -> None:
    for _ in range(20):
        assert post(api_client, {}).status_code == 400
    response = post(api_client, {})

    check(response, 429, "too_many_requests", retryable=True)
    assert 0 < int(response["Retry-After"]) <= 60


def bad_requests_from(client: APIClient, count: int, **headers: str) -> set[int]:
    return {client.post(URL, {}, format="json", headers=headers).status_code for _ in range(count)}


def test_each_visitor_behind_the_proxy_has_their_own_limit(
    api_client: APIClient, settings: Settings
) -> None:
    settings.VISITOR_ADDRESS_HEADER = "CF-Connecting-IP"

    # The address of the proxy itself changes, and visitors can write anything here.
    for number in range(20):
        ip = {"CF-Connecting-IP": "1.1.1.1", "X-Forwarded-For": f"9.9.9.{number}"}
        assert bad_requests_from(api_client, 1, **ip) == {400}
    assert bad_requests_from(api_client, 1, **{"CF-Connecting-IP": "1.1.1.1"}) == {429}
    assert bad_requests_from(api_client, 1, **{"CF-Connecting-IP": "2.2.2.2"}) == {400}


def test_without_a_proxy_a_faked_address_is_ignored(api_client: APIClient) -> None:
    for number in range(20):
        bad_requests_from(api_client, 1, **{"CF-Connecting-IP": f"9.9.9.{number}"})

    assert bad_requests_from(api_client, 1, **{"CF-Connecting-IP": "9.9.9.99"}) == {429}


def test_other_failures_use_the_same_shape(
    api_client: APIClient, trip: Any, routing: FakeRouting
) -> None:
    check(api_client.get("/api/nothing"), 404, "not_found")
    check(api_client.get(URL), 405, "method_not_allowed")
    routing.error = RuntimeError("secret detail")
    response = post(api_client, trip)
    check(response, 500, "internal_error", retryable=True)
    assert "secret detail" not in response.text
