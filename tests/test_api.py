import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app("sqlite://")) as test_client:
        yield test_client


def test_locker_crud(client):
    created = client.post(
        "/api/v1/lockers",
        json={"locker_number": "A-101", "student_name": "Taylor", "location": "North Hall"},
    )
    assert created.status_code == 201
    locker = created.json()
    locker_id = locker["id"]

    assert client.get(f"/api/v1/lockers/{locker_id}").json()["locker_number"] == "A-101"
    assert client.get("/api/v1/lockers").json()[0]["id"] == locker_id

    updated = client.put(
        f"/api/v1/lockers/{locker_id}",
        json={"locker_number": "A-102", "student_name": "Taylor", "location": "East Hall"},
    )
    assert updated.status_code == 200
    assert updated.json()["locker_number"] == "A-102"
    assert updated.json()["location"] == "East Hall"

    assert client.delete(f"/api/v1/lockers/{locker_id}").status_code == 204
    assert client.get(f"/api/v1/lockers/{locker_id}").status_code == 404


def test_item_crud_and_locker_assignment(client):
    locker = client.post(
        "/api/v1/lockers",
        json={"locker_number": "B-201", "location": "South Hall"},
    ).json()
    created = client.post(
        "/api/v1/items",
        json={"name": "Science notebook", "description": "Blue cover", "locker_id": locker["id"]},
    )
    assert created.status_code == 201
    item_id = created.json()["id"]
    assert created.json()["locker_id"] == locker["id"]
    assert client.get(f"/api/v1/items/{item_id}").json()["name"] == "Science notebook"
    assert client.get("/api/v1/items").json()[0]["id"] == item_id

    updated = client.put(
        f"/api/v1/items/{item_id}",
        json={"name": "Math notebook", "description": None, "locker_id": None},
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Math notebook"
    assert updated.json()["locker_id"] is None

    assert client.delete(f"/api/v1/items/{item_id}").status_code == 204
    assert client.get(f"/api/v1/items/{item_id}").status_code == 404


def test_duplicate_locker_number_returns_conflict(client):
    payload = {"locker_number": "C-301", "location": "West Hall"}
    assert client.post("/api/v1/lockers", json=payload).status_code == 201
    response = client.post("/api/v1/lockers", json=payload)
    assert response.status_code == 409
    assert response.json()["detail"] == "Locker number already exists"


def test_missing_resources_return_not_found(client):
    assert client.get("/api/v1/lockers/999").status_code == 404
    assert client.put(
        "/api/v1/lockers/999",
        json={"locker_number": "Z-999", "location": "Unknown"},
    ).status_code == 404
    assert client.delete("/api/v1/items/999").status_code == 404


def test_item_cannot_reference_missing_locker(client):
    response = client.post(
        "/api/v1/items",
        json={"name": "Lost textbook", "locker_id": 404},
    )
    assert response.status_code == 404
    assert response.json()["detail"] == "Locker not found"


def test_invalid_payload_is_rejected(client):
    response = client.post(
        "/api/v1/lockers",
        json={"locker_number": "", "location": ""},
    )
    assert response.status_code == 422


def test_openapi_documents_versioned_crud_routes(client):
    schema = client.get("/openapi.json").json()
    assert schema["info"]["title"] == "Student Locker API"
    assert set(schema["paths"]["/api/v1/lockers"]) == {"get", "post"}
    assert set(schema["paths"]["/api/v1/lockers/{locker_id}"]) == {
        "get",
        "put",
        "delete",
    }
    assert set(schema["paths"]["/api/v1/items"]) == {"get", "post"}
    assert set(schema["paths"]["/api/v1/items/{item_id}"]) == {
        "get",
        "put",
        "delete",
    }
    locker_create = schema["paths"]["/api/v1/lockers"]["post"]
    assert "LockerCreate" in locker_create["requestBody"]["content"]["application/json"]["schema"]["$ref"]
    assert locker_create["responses"]["201"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/LockerRead"
    )
    assert locker_create["responses"]["409"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/ErrorResponse"
    )
    locker_read = schema["paths"]["/api/v1/lockers/{locker_id}"]["get"]
    assert locker_read["responses"]["404"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/ErrorResponse"
    )
    assert "HTTPValidationError" in locker_create["responses"]["422"]["content"][
        "application/json"
    ]["schema"]["$ref"]


def test_health_endpoint_reports_ok_and_version(client, monkeypatch):
    """Integration test: the endpoint the CD pipeline polls after deploying."""
    monkeypatch.setenv("APP_VERSION", "test-sha")
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "test-sha"}
