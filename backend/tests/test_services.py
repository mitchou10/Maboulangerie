from fastapi.testclient import TestClient

from app.main import app
from app.routers.services import AVAILABLE_SERVICES

client = TestClient(app)


def test_list_services_is_public_and_returns_the_catalogue() -> None:
    response = client.get("/api/services")

    assert response.status_code == 200
    body = response.json()
    assert len(body) == len(AVAILABLE_SERVICES)
    assert {"name": "OCR", "description": AVAILABLE_SERVICES[0].description} in body


def test_list_services_entries_have_a_name_and_description() -> None:
    response = client.get("/api/services")

    for service in response.json():
        assert service["name"]
        assert service["description"]
