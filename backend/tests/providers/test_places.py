from pathlib import Path

import httpx
import pytest

from planner.domain.geo import Coordinate, distance_miles
from planner.providers.errors import PlacesUnavailable
from planner.providers.places import RESULTS, PhotonClient, Place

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
