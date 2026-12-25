from rest_framework.test import APIClient


def test_health_reports_ok(api_client: APIClient) -> None:
    response = api_client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_rejects_other_methods(api_client: APIClient) -> None:
    assert api_client.post("/api/health").status_code == 405
