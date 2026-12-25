import json
from pathlib import Path

from rest_framework.test import APIClient


def test_the_reference_lists_every_address(api_client: APIClient) -> None:
    schema = api_client.get("/api/schema", headers={"Accept": "application/json"})

    assert schema.status_code == 200
    assert b"/api/trips/plan" in schema.content
    assert b"/api/places" in schema.content


def test_the_reference_page_opens(api_client: APIClient) -> None:
    response = api_client.get("/api/docs")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/html")


def test_the_frontend_has_the_current_reference(api_client: APIClient) -> None:
    """If this fails, follow "API types" in docs/frontend.md."""
    schema = api_client.get("/api/schema", headers={"Accept": "application/json"})
    copy = Path(__file__).parents[3] / "frontend/src/api/openapi.json"

    assert json.loads(copy.read_text()) == json.loads(schema.content)
