from datetime import UTC, datetime, timedelta

import pytest

from planner.domain.geo import Coordinate
from planner.providers.errors import PlacesUnavailable
from planner.providers.places import Place
from planner.services.place_search import PAUSE_AFTER_FAILURE, PlaceSearch


class FakePlaces:
    def __init__(self, name: str) -> None:
        self.found = [Place(name, Coordinate(40, -100))]
        self.fails = False
        self.searches: list[str] = []

    def search(self, text: str) -> list[Place]:
        self.searches.append(text)
        if self.fails:
            raise PlacesUnavailable("refused")
        return self.found


class Clock:
    now = datetime(2026, 12, 27, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def first() -> FakePlaces:
    return FakePlaces("first")


@pytest.fixture
def fallback() -> FakePlaces:
    return FakePlaces("fallback")


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def places(first: FakePlaces, fallback: FakePlaces, clock: Clock) -> PlaceSearch:
    return PlaceSearch(first, fallback, clock)


def test_the_fallback_is_not_used_while_the_first_answers(
    places: PlaceSearch, first: FakePlaces, fallback: FakePlaces
) -> None:
    first.found = []

    assert places.search("nowhere") == []
    assert fallback.searches == []


def test_the_fallback_answers_and_the_first_is_left_alone_for_a_while(
    places: PlaceSearch, first: FakePlaces, fallback: FakePlaces, clock: Clock
) -> None:
    first.fails = True
    assert places.search("Denver") == fallback.found
    assert places.search("Chicago") == fallback.found
    assert first.searches == ["denver"]

    first.fails = False
    clock.now += PAUSE_AFTER_FAILURE
    assert places.search("Boston") == first.found


def test_only_useful_fallback_answers_are_kept(
    places: PlaceSearch, first: FakePlaces, fallback: FakePlaces, clock: Clock
) -> None:
    first.fails = True
    places.search("denver")
    fallback.found = []
    places.search("1 main street")

    first.fails = False
    clock.now += timedelta(hours=1)
    assert places.search("denver")[0].name == "fallback"
    assert places.search("1 main street") == first.found


def test_both_failing_is_an_error(
    places: PlaceSearch, first: FakePlaces, fallback: FakePlaces
) -> None:
    first.fails = fallback.fails = True

    with pytest.raises(PlacesUnavailable):
        places.search("denver")
