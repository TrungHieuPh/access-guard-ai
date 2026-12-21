from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.deps import ServiceContainer, get_service_container
from app.core.enums import Role
from app.main import app


@pytest.fixture
def client(container: ServiceContainer) -> Iterator[TestClient]:
    app.dependency_overrides[get_service_container] = lambda: container
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _login(client: TestClient, role: Role) -> dict[str, str]:
    response = client.post("/auth/login", json={"role": role})
    assert response.status_code == 200
    assert response.json()["role"] == role
    return {"Authorization": f"Bearer {response.json()['token']}"}


def test_routes_require_a_token(client: TestClient) -> None:
    assert client.get("/requests").status_code in (401, 403)
    assert client.get("/requests", headers={"Authorization": "Bearer not-a-jwt"}).status_code == 401


def test_directory_matches_the_frontend_contract(client: TestClient) -> None:
    headers = _login(client, Role.HR_MANAGER)

    employees = client.get("/employees", headers=headers).json()["items"]
    roles = client.get("/roles", headers=headers).json()

    assert set(employees[0]) == {"id", "full_name", "email", "department", "title", "status"}
    assert len(employees) == 10
    assert {"department": "Finance", "title": "Finance Manager"} in roles


def test_offboarding_end_to_end_over_http(client: TestClient) -> None:
    hr_headers = _login(client, Role.HR_MANAGER)
    admin_headers = _login(client, Role.IT_ADMIN)

    created = client.post(
        "/requests", headers=hr_headers, json={"type": "OFFBOARDING", "employee_id": "E003", "reason": "Nghỉ việc"}
    )
    assert created.status_code == 201
    request_id = created.json()["id"]
    assert created.json()["status"] == "DRAFT"
    assert created.json()["dry_run"] is None

    previewed = client.post(f"/requests/{request_id}/dry-run", headers=hr_headers).json()
    assert previewed["status"] == "DRY_RUN"
    assert set(previewed["dry_run"]) == {"generated_at", "diff", "blast_radius", "sod_violations", "ai_explanation"}
    assert set(previewed["dry_run"]["diff"][0]) == {"system", "resource", "permission", "action", "note"}
    assert set(previewed["dry_run"]["ai_explanation"]) == {"summary", "recommendations", "citations"}

    assert client.post(f"/requests/{request_id}/submit", headers=hr_headers).json()["status"] == "PENDING_HITL"

    denied = client.post(f"/requests/{request_id}/approve", headers=hr_headers)
    assert denied.status_code == 403
    assert "IT_ADMIN" in denied.json()["detail"]

    assert client.post(f"/requests/{request_id}/approve", headers=admin_headers).json()["status"] == "EXECUTED"
    assert client.post(f"/requests/{request_id}/approve", headers=admin_headers).status_code == 409
    assert client.post(f"/requests/{request_id}/rollback", headers=admin_headers).json()["status"] == "ROLLED_BACK"

    assert [item["id"] for item in client.get("/requests", headers=hr_headers).json()["items"]] == [request_id]
    assert client.get(f"/requests/{request_id}", headers=hr_headers).json()["status"] == "ROLLED_BACK"

    logs = client.get("/audit-logs", headers=admin_headers).json()["items"]
    assert [log["action"] for log in reversed(logs)] == [
        "DRIFT_SCAN",
        "CREATE_REQUEST",
        "RUN_DRY_RUN",
        "SUBMIT_FOR_APPROVAL",
        "EXECUTE_DENIED",
        "EXECUTE",
        "EXECUTE_FAILED",
        "ROLLBACK",
    ]
    assert logs[0]["actor_role"] == "IT_ADMIN"
    assert logs[-1]["prev_hash"] == "0" * 64


def test_critical_sod_conflict_returns_409_over_http(client: TestClient) -> None:
    hr_headers = _login(client, Role.HR_MANAGER)
    admin_headers = _login(client, Role.IT_ADMIN)
    payload = {
        "type": "INTERNAL_TRANSFER",
        "employee_id": "E002",
        "to_role": {"department": "Finance", "title": "Finance Manager"},
        "handover_keep_old_access": True,
        "reason": "Thăng chức",
    }

    request_id = client.post("/requests", headers=hr_headers, json=payload).json()["id"]
    previewed = client.post(f"/requests/{request_id}/dry-run", headers=hr_headers).json()
    assert previewed["dry_run"]["sod_violations"][0]["rule_id"] == "SOD-001"
    assert previewed["dry_run"]["sod_violations"][0]["severity"] == "CRITICAL"
    client.post(f"/requests/{request_id}/submit", headers=hr_headers)

    blocked = client.post(f"/requests/{request_id}/approve", headers=admin_headers)

    assert blocked.status_code == 409
    assert "SOD-001" in blocked.json()["detail"]


def test_unknown_request_and_invalid_payload(client: TestClient) -> None:
    headers = _login(client, Role.HR_MANAGER)

    assert client.get("/requests/REQ-9999", headers=headers).status_code == 404
    assert (
        client.post("/requests", headers=headers, json={"type": "ONBOARDING", "employee_id": "E001"}).status_code == 400
    )
    assert client.post("/requests", headers=headers, json={"type": "NOPE", "employee_id": "E001"}).status_code == 422
