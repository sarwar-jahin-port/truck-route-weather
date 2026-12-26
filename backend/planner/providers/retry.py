from collections.abc import Callable, Mapping, Sequence

import httpx


def get_with_retry(
    http: httpx.Client,
    url: str,
    params: Mapping[str, str | Sequence[str]],
    before: Callable[[], None] = lambda: None,
) -> httpx.Response:
    """Retry once after a temporary failure, but never after a rate limit.

    `before` runs ahead of each attempt. The last transport error is raised.
    """
    for attempt in (1, 2):
        before()
        try:
            response = http.get(url, params=params)
        except httpx.TransportError:
            if attempt == 2:
                raise
            continue
        if response.status_code < 500 or attempt == 2:
            return response
    raise AssertionError("unreachable")
