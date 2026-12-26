from pathlib import Path

import httpx
import pytest

from planner.domain.geo import Coordinate, distance_miles
from planner.providers.errors import PlacesUnavailable
from planner.providers.places import RESULTS, OpenMeteoPlaces, PhotonClient, Place

RECORDINGS = Path(__file__).resolve().parent.parent / "recordings"


def search(response: httpx.Response) -> list[Place]:
    transport = httpx.MockTransport(lambda request: response)
    return PhotonClient(httpx.Client(base_url="https://places.test", transport=transport)).search(
        "x"
    )


def feature(lat: float = 40.0, lon: float = -100.0, **about: str) -> dict[str, object]:
    return {"geometry": {"coordinates": [lon, lat]}, "properties": about}


def test_a_real_answer_tells_places_with_the_same_name_apart() -> None:
    body = (RECORDINGS / "photon_springfield.json").read_bytes()
    places = search(httpx.Response(200, content=body))

    names = [place.name for place in places]
    assert {"Springfield, Illinois", "Springfield, Missouri"} <= set(names)
    assert len(names) <= RESULTS
    [illinois] = [place for place in places if place.name == "Springfield, Illinois"]
    assert distance_miles(illinois.position, Coordinate(39.80, -89.64)) < 5


def test_names_show_the_street_and_a_foreign_country_without_repeats() -> None:
    address = feature(
        housenumber="233", street="South Wacker Drive", city="Chicago", state="Illinois",
        countrycode="US", country="United States",
    )  # fmt: skip
    dhaka = feature(name="Dhaka", city="Dhaka", country="Bangladesh", countrycode="BD")

    places = search(httpx.Response(200, json={"features": [address, dhaka]}))

    assert [place.name for place in places] == [
        "233 South Wacker Drive, Chicago, Illinois",
        "Dhaka, Bangladesh",
    ]


def test_the_same_place_is_listed_once_and_nameless_ones_are_skipped() -> None:
    twice = [feature(name="Joliet"), feature(lat=40.01, name="Joliet"), feature()]

    assert len(search(httpx.Response(200, json={"features": twice}))) == 1


@pytest.mark.parametrize(
    "response",
    [httpx.Response(403), httpx.Response(200, text="<html>"), httpx.Response(200, json={})],
)
def test_bad_answers_are_reported_as_unavailable(response: httpx.Response) -> None:
    with pytest.raises(PlacesUnavailable):
        search(response)


def fallback_search(response: httpx.Response) -> list[Place]:
    transport = httpx.MockTransport(lambda request: response)
    http = httpx.Client(base_url="https://places.test", transport=transport)
    return OpenMeteoPlaces(http).search("x")


def test_the_fallback_lists_towns_but_not_parks_or_airports() -> None:
    body = (RECORDINGS / "open_meteo_denver.json").read_bytes()
    assert b"Denver Athletic Club" in body

    [denver] = fallback_search(httpx.Response(200, content=body))

    assert denver.name == "Denver, Colorado"
    assert distance_miles(denver.position, Coordinate(39.74, -104.98)) < 5


@pytest.mark.parametrize(
    ("text", "known_as", "asked"),
    [
        ("denver", "denver", 1),
        ("denver co", "denver, co", 2),
        ("salt lake city utah", "salt lake city, utah", 2),
        ("fargo north dakota", "fargo, north dakota", 3),
        ("nowhere, utah", None, 1),
        ("nowhere", None, 1),
    ],
)
def test_the_fallback_finds_a_town_and_state_without_a_comma(
    text: str, known_as: str | None, asked: int
) -> None:
    names = []

    def answer(request: httpx.Request) -> httpx.Response:
        names.append(request.url.params["name"])
        if names[-1] == known_as:
            return httpx.Response(200, content=(RECORDINGS / "open_meteo_denver.json").read_bytes())
        return httpx.Response(200, json={"generationtime_ms": 0.1})

    http = httpx.Client(base_url="https://places.test", transport=httpx.MockTransport(answer))
    assert bool(OpenMeteoPlaces(http).search(text)) == (known_as is not None)
    assert len(names) == asked


def test_the_fallback_finding_nothing_is_not_an_error() -> None:
    assert fallback_search(httpx.Response(200, json={"generationtime_ms": 0.1})) == []


@pytest.mark.parametrize(
    "response",
    [httpx.Response(429), httpx.Response(200, text="<html>"), httpx.Response(200, json={})],
)
def test_bad_answers_from_the_fallback_are_unavailable(response: httpx.Response) -> None:
    with pytest.raises(PlacesUnavailable):
        fallback_search(response)
