"""The bundled map data. See scripts/ for how the city and outline files are created."""

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from planner.domain.borders import Borders, Land
from planner.domain.cities import City
from planner.domain.closures import MonthDay, WinterClosure
from planner.domain.geo import Coordinate

DATA = Path(__file__).resolve().parent.parent / "data"
CITY_FILE = DATA / "cities.json"
OUTLINE_FILE = DATA / "country_outlines.json"
CLOSURE_FILE = DATA / "winter_closures.json"


@dataclass(frozen=True)
class MapData:
    cities: tuple[City, ...]
    borders: Borders
    closures: tuple[WinterClosure, ...]


@cache
def load_map_data() -> MapData:
    cities = json.loads(CITY_FILE.read_text(encoding="utf-8"))["cities"]
    lands = json.loads(OUTLINE_FILE.read_text(encoding="utf-8"))["lands"]
    roads = json.loads(CLOSURE_FILE.read_text(encoding="utf-8"))["roads"]
    return MapData(
        cities=tuple(
            City(name, region, country, Coordinate(lat, lon), population)
            for name, region, country, lat, lon, population in cities
        ),
        borders=Borders(
            Land(country, tuple(Coordinate(lat, lon) for lat, lon in outline))
            for country, outline in lands
        ),
        closures=tuple(
            WinterClosure(name, Coordinate(lat, lon), _month_day(closes), _month_day(opens))
            for name, lat, lon, closes, opens in roads
        ),
    )


def _month_day(text: str) -> MonthDay:
    month, day = text.split("-")
    return int(month), int(day)
