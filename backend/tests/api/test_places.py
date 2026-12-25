import logging

import httpx
import pytest
from rest_framework.test import APIClient

from planner.api import dependencies


@pytest.fixture(autouse=True)
def _new_search() -> None:
    dependencies.place_search.cache_clear()


@pytest.fixture
def answers(monkeypatch: pytest.MonkeyPatch) -> list[httpx.Request]:
    """Answers place searches without a network, and lists them."""
    requests: list[httpx.Request] = []

    def answer(transport: object, request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.params["q"] == "broken":
            return httpx.Response(403)
        about = {"name": "Chicago", "state": "Illinois", "countrycode": "US"}
        feature = {"geometry": {"coordinates": [-87.62443, 41.87555]}, "properties": about}
        return httpx.Response(200, json={"features": [feature]})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", answer)
    return requests


def test_places_have_a_time_zone(api_client: APIClient, answers: list[httpx.Request]) -> None:
    response = api_client.get("/api/places", {"q": "chicago"})

    assert response.json() == {
        "places": [
            {
                "name": "Chicago, Illinois",
                "lat": 41.87555,
                "lon": -87.62443,
                "time_zone": "America/Chicago",
            }
        ]
    }


def test_the_same_search_is_sent_once(api_client: APIClient, answers: list[httpx.Request]) -> None:
    for text in ("Chicago", " chicago "):
        api_client.get("/api/places", {"q": text})

    assert len(answers) == 1


@pytest.mark.parametrize("query", [{}, {"q": "a"}, {"q": "a" * 201}])
def test_searches_need_a_sensible_length(
    api_client: APIClient, answers: list[httpx.Request], query: dict[str, str]
) -> None:
    response = api_client.get("/api/places", query)

    assert (response.status_code, response.json()["code"]) == (400, "invalid_input")
    assert list(response.json()["fields"]) == ["q"]
    assert not answers


def test_places_unavailable(api_client: APIClient, answers: list[httpx.Request]) -> None:
    response = api_client.get("/api/places", {"q": "broken"})

    assert (response.status_code, response.json()["code"]) == (503, "places_unavailable")


def test_logs_name_the_service_but_not_the_place(
    api_client: APIClient, answers: list[httpx.Request], caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="planner"):
        api_client.get("/api/places", {"q": "chicago"})

    assert "places answered 200" in caplog.text
    assert "chicago" not in caplog.text.lower()
