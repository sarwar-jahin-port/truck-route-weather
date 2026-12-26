"""Place search from a Photon server, or from Open-Meteo, which knows no street addresses."""

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import httpx

from planner.domain.geo import Coordinate, distance_miles
from planner.providers.errors import PlacesUnavailable
from planner.providers.retry import get_with_retry

RESULTS = 6
SAME_PLACE_MILES = 10.0

POPULATED_PLACE = "PPL"  # The start of its GeoNames codes, such as PPLA for a state capital.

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
        return _distinct(_search(self._http, "/api/", params, _read_photon))


class OpenMeteoPlaces:
    """Knows cities, towns and postcodes, but no street addresses."""

    def __init__(self, http: httpx.Client) -> None:
        self._http = http

    def search(self, text: str) -> list[Place]:
        """Matches, best first."""
        for name in _with_state_apart(text):
            # Parks, airports and hills are left out below, so ask for more than are shown.
            params = {"name": name, "count": str(4 * RESULTS), "language": "en"}
            if places := _distinct(_search(self._http, "/v1/search", params, _read_open_meteo)):
                return places
        return []


def _with_state_apart(text: str) -> Iterator[str]:
    """The text, then with a comma before its last words, as in "Fargo, North Dakota".

    Open-Meteo finds nothing when a town and its state are not separated by a comma.
    """
    yield text
    words = text.split()
    if "," not in text:
        for state_words in (1, 2):
            if len(words) > state_words:
                yield f"{' '.join(words[:-state_words])}, {' '.join(words[-state_words:])}"


def _search(
    http: httpx.Client,
    path: str,
    params: Mapping[str, str | Sequence[str]],
    read: Callable[[Any], list[Place]],
) -> list[Place]:
    try:
        response = get_with_retry(http, path, params)
        response.raise_for_status()
        return read(response.json())
    except httpx.HTTPError as error:
        raise PlacesUnavailable("The place search did not respond.") from error
    except (ValueError, KeyError, TypeError) as error:
        raise PlacesUnavailable("The place search sent an unreadable answer.") from error


def _distinct(found: Iterable[Place]) -> list[Place]:
    places: list[Place] = []
    for place in found:
        if not any(_is_same(place, other) for other in places):
            places.append(place)
    return places[:RESULTS]


def _read_photon(body: Any) -> list[Place]:
    return [place for feature in body["features"] if (place := _parse_photon(feature))]


def _read_open_meteo(body: Any) -> list[Place]:
    if "generationtime_ms" not in body:
        raise ValueError("This is not an answer to a search.")
    # The results are left out when there are none.
    return [
        _place(
            (raw["name"], raw.get("admin1")),
            (raw.get("country_code"), raw.get("country")),
            Coordinate(raw["latitude"], raw["longitude"]),
        )
        for raw in body.get("results", [])
        if raw["feature_code"].startswith(POPULATED_PLACE)
    ]


def _parse_photon(feature: dict[str, Any]) -> Place | None:
    lon, lat = feature["geometry"]["coordinates"]
    about = feature["properties"]
    street = " ".join(filter(None, (about.get("housenumber"), about.get("street"))))
    parts = (about.get("name"), street, about.get("city"), about.get("state"))
    if not any(parts):
        return None
    country = (about.get("countrycode"), about.get("country"))
    return _place(parts, country, Coordinate(lat, lon))


def _place(
    parts: Iterable[str | None], country: tuple[str | None, str | None], position: Coordinate
) -> Place:
    """The state is always shown, because many places share a name."""
    code, name = country
    shown = [*parts, None if code == "US" else name]
    return Place(", ".join(dict.fromkeys(part for part in shown if part)), position)


def _is_same(a: Place, b: Place) -> bool:
    return a.name == b.name and distance_miles(a.position, b.position) < SAME_PLACE_MILES
