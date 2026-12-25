"""Place search from a Photon server."""

from dataclasses import dataclass
from typing import Any

import httpx

from planner.domain.geo import Coordinate, distance_miles
from planner.providers.errors import PlacesUnavailable
from planner.providers.retry import get_with_retry

RESULTS = 6
SAME_PLACE_MILES = 10.0

# Things a truck can drive to. This leaves out countries, states and rivers.
LAYERS = ("city", "district", "locality", "street", "house")

# Prefer matches near the middle of the US, without hiding the rest of the world.
BIAS = {"lat": "39", "lon": "-98", "zoom": "4", "location_bias_scale": "0.3"}


@dataclass(frozen=True, slots=True)
class Place:
    name: str
    position: Coordinate


class PhotonClient:
    def __init__(self, http: httpx.Client) -> None:
        self._http = http

    def search(self, text: str) -> list[Place]:
        """Matches, best first."""
        # Some answers are the same place twice, so ask for more than are shown.
        params = {"q": text, "limit": str(2 * RESULTS), "lang": "en", "layer": LAYERS, **BIAS}
        try:
            response = get_with_retry(self._http, "/api/", params)
            response.raise_for_status()
            found = [_parse(feature) for feature in response.json()["features"]]
        except httpx.HTTPError as error:
            raise PlacesUnavailable("The place search did not respond.") from error
        except (ValueError, KeyError, TypeError) as error:
            raise PlacesUnavailable("The place search sent an unreadable answer.") from error

        places: list[Place] = []
        for place in found:
            if place and not any(_is_same(place, other) for other in places):
                places.append(place)
        return places[:RESULTS]


def _parse(feature: dict[str, Any]) -> Place | None:
    lon, lat = feature["geometry"]["coordinates"]
    about = feature["properties"]
    street = " ".join(filter(None, (about.get("housenumber"), about.get("street"))))
    # The state is always shown, because many places share a name.
    country = None if about.get("countrycode") == "US" else about.get("country")
    parts = (about.get("name"), street, about.get("city"), about.get("state"), country)
    name = ", ".join(dict.fromkeys(part for part in parts if part))
    return Place(name, Coordinate(lat, lon)) if name else None


def _is_same(a: Place, b: Place) -> bool:
    return a.name == b.name and distance_miles(a.position, b.position) < SAME_PLACE_MILES
