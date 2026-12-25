from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from planner.domain.geo import Coordinate, distance_miles
from planner.providers.errors import NoRouteFound, RoutingUnavailable
from planner.providers.rate_limit import RateLimiter
from planner.providers.routing import OsrmClient

RECORDINGS = Path(__file__).resolve().parent.parent / "recordings"
BOULDER, GOLDEN = Coordinate(40.0150, -105.2705), Coordinate(39.7555, -105.2211)
LOUISVILLE, BROOMFIELD = Coordinate(39.9778, -105.0897), Coordinate(39.9205, -105.0866)

Handler = Callable[[httpx.Request], httpx.Response]


def client(handler: Handler) -> OsrmClient:
    http = httpx.Client(base_url="https://routing.test", transport=httpx.MockTransport(handler))
    return OsrmClient(http, RateLimiter(0))


def recorded(name: str, status: int = 200) -> Handler:
    body = (RECORDINGS / name).read_bytes()
    return lambda request: httpx.Response(status, content=body)


def test_alternatives_reads_a_real_response() -> None:
    [route] = client(recorded("osrm_alternatives.json")).alternatives(BOULDER, GOLDEN)

    assert route.miles == pytest.approx(32208.6 / 1609.344, abs=0.05)
    assert distance_miles(route.points[0], BOULDER) < 0.2
    assert distance_miles(route.points[-1], GOLDEN) < 0.2


def test_time_includes_delays_at_turns() -> None:
    [route] = client(recorded("osrm_alternatives.json")).alternatives(BOULDER, GOLDEN)

    assert route.seconds == pytest.approx(2039.9)


def test_routes_via_takes_each_route_out_of_one_long_drive() -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return recorded("osrm_two_vias.json")(request)

    first, second = client(handler).routes_via(BOULDER, [LOUISVILLE, BROOMFIELD], GOLDEN)

    # The first route is the same as when it is asked for alone.
    [alone] = client(recorded("osrm_via.json")).routes_via(BOULDER, [LOUISVILLE], GOLDEN)
    assert first.miles == pytest.approx(alone.miles, abs=0.05)
    assert first.seconds == pytest.approx(alone.seconds, rel=0.01)

    assert len(paths) == 1
    assert paths[0].count(";") == 5
    for route, via in ((first, LOUISVILLE), (second, BROOMFIELD)):
        assert distance_miles(route.points[0], BOULDER) < 0.2
        assert distance_miles(route.points[-1], GOLDEN) < 0.2
        assert min(distance_miles(point, via) for point in route.points) < 0.2


def test_a_line_that_does_not_match_its_legs_is_refused() -> None:
    with pytest.raises(RoutingUnavailable, match="unreadable"):
        client(recorded("osrm_via.json")).routes_via(BOULDER, [LOUISVILLE, BROOMFIELD], GOLDEN)


def test_requests_put_longitude_first() -> None:
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        return recorded("osrm_alternatives.json")(request)

    client(handler).alternatives(BOULDER, GOLDEN)

    assert paths == ["/route/v1/driving/-105.270500,40.015000;-105.221100,39.755500"]


def test_seconds_via_adds_both_halves() -> None:
    times = client(recorded("osrm_table.json")).seconds_via(
        BOULDER, [LOUISVILLE, BROOMFIELD], GOLDEN
    )

    assert times == pytest.approx([1234.4 + 2124.3, 1136.1 + 1803.1])


def test_seconds_via_marks_unreachable_places() -> None:
    body = {"code": "Ok", "durations": [[0, None, 9], [None, 0, 5], [9, 5, 0]]}

    times = client(lambda _: httpx.Response(200, json=body)).seconds_via(
        BOULDER, [LOUISVILLE], GOLDEN
    )

    assert times == [None]


def test_no_road_between_places() -> None:
    with pytest.raises(NoRouteFound):
        client(recorded("osrm_no_route.json", status=400)).alternatives(BOULDER, GOLDEN)


def test_a_temporary_failure_is_retried_once() -> None:
    answers = [httpx.Response(503), recorded("osrm_alternatives.json")(httpx.Request("GET", "/"))]

    assert client(lambda _: answers.pop(0)).alternatives(BOULDER, GOLDEN)
    assert not answers


@pytest.mark.parametrize(("status", "expected_calls"), [(503, 2), (429, 1)])
def test_lasting_failures_and_rate_limits_are_reported(status: int, expected_calls: int) -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(status, text="busy")

    with pytest.raises(RoutingUnavailable):
        client(handler).alternatives(BOULDER, GOLDEN)
    assert calls == expected_calls


def test_a_timeout_is_reported_after_one_retry() -> None:
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(RoutingUnavailable):
        client(handler).alternatives(BOULDER, GOLDEN)
    assert calls == 2


def test_a_changed_response_format_is_reported() -> None:
    body = {"code": "Ok", "routes": [{"legs": []}]}

    with pytest.raises(RoutingUnavailable, match="unreadable"):
        client(lambda _: httpx.Response(200, json=body)).alternatives(BOULDER, GOLDEN)
