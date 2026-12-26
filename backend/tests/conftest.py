from collections.abc import Iterator

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient


@pytest.fixture
def api_client() -> Iterator[APIClient]:
    cache.clear()  # Request limits are counted here.
    yield APIClient(raise_request_exception=False)
    cache.clear()
