"""Measures the API with a generated company: `python -m scripts.benchmark_scale --employees 4000 100000`.

Everything runs in this process on the in-memory stores and the mock systems, so the times are pure CPU cost:
no network, no database and no LLM call. Real GitHub/Jira calls and a real database add their own latency.
"""

import argparse
import asyncio
import random
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from statistics import median
from time import perf_counter

from fastapi.testclient import TestClient

from app.api.deps import build_service_container, get_service_container
from app.core.config import Settings
from app.core.enums import EmployeeStatus, Role, StorageBackend, SystemType
from app.main import app
from app.schemas.account import AccountPermissionSchema
from app.schemas.request import EmployeeSchema
from app.services.ai.risk_explainer import TemplateRiskExplainer
from app.services.seed import ROLE_BASELINES, CompanyData

DEFAULT_EMPLOYEE_COUNTS = (4_000, 100_000)
RANDOM_SEED = 19
GHOST_SHARE = 0.01
DRIFT_SHARE = 0.02
REQUESTS_PER_EMPLOYEE = 0.05
READ_REPEATS = 5
APPROVAL_REPEATS = 5
MILLISECONDS = 1000
BYTES_PER_KILOBYTE = 1024
LABEL_WIDTH = 46
SEARCH_TEXT = "nguyen van an"
AGENT_MESSAGE = "Nhân viên Nguyễn Văn An nghỉ việc từ thứ Hai"

FAMILY_NAMES = ("Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Võ", "Đặng", "Bùi", "Đỗ", "Ngô")
MIDDLE_NAMES = ("Văn", "Thị", "Minh", "Thu", "Gia", "Thanh", "Quang", "Ngọc", "Hữu", "Khánh")
GIVEN_NAMES = ("An", "Bình", "Châu", "Dũng", "Hà", "Huy", "Lan", "Long", "Mai", "Nam", "Phúc", "Tùng")

EXCESS_PERMISSION = AccountPermissionSchema(system=SystemType.ERP, resource="Payroll", permission="Run/Edit")


def generate_company(employee_count: int) -> CompanyData:
    """Same seed, same company. Most people hold their role baseline; a few are ghosts or have excess access."""
    generator = random.Random(RANDOM_SEED)
    job_roles = list(ROLE_BASELINES)
    employees: list[EmployeeSchema] = []
    holdings: dict[str, frozenset[AccountPermissionSchema]] = {}
    for number in range(1, employee_count + 1):
        job_role = generator.choice(job_roles)
        draw = generator.random()
        employee = EmployeeSchema(
            id=f"N{number:06d}",
            full_name=" ".join(generator.choice(names) for names in (FAMILY_NAMES, MIDDLE_NAMES, GIVEN_NAMES)),
            email=f"n{number:06d}@example.com",
            department=job_role.department,
            title=job_role.title,
            status=EmployeeStatus.TERMINATED if draw < GHOST_SHARE else EmployeeStatus.ACTIVE,
        )
        has_excess = GHOST_SHARE <= draw < GHOST_SHARE + DRIFT_SHARE
        employees.append(employee)
        holdings[employee.id] = ROLE_BASELINES[job_role] | ({EXCESS_PERMISSION} if has_excess else frozenset())
    return CompanyData(employees, holdings, {})


def _report(label: str, seconds: float, note: str = "") -> None:
    sys.stdout.write(f"  {label:<{LABEL_WIDTH}} {seconds * MILLISECONDS:>10.1f} ms  {note}\n")
    sys.stdout.flush()


def _time_call(call: Callable[[], object]) -> float:
    started_at = perf_counter()
    call()
    return perf_counter() - started_at


class ApiProbe:
    """One signed-in person calling the API in-process. Any error status stops the benchmark."""

    def __init__(self, client: TestClient, role: Role) -> None:
        self._client = client
        token = client.post("/auth/login", json={"role": role}).raise_for_status().json()["token"]
        self._headers = {"Authorization": f"Bearer {token}"}

    def get(self, path: str) -> bytes:
        return self._client.get(path, headers=self._headers).raise_for_status().content

    def post(self, path: str, body: dict[str, str] | None = None) -> dict[str, object]:
        return self._client.post(path, headers=self._headers, json=body).raise_for_status().json()

    def create_offboarding(self, employee: EmployeeSchema) -> str:
        return str(self.post("/requests", {"type": "OFFBOARDING", "employee_id": employee.id})["id"])


def _measure_read(probe: ApiProbe, path: str) -> None:
    seconds = median(_time_call(lambda: probe.get(path)) for _ in range(READ_REPEATS))
    _report(f"GET {path}", seconds, f"{len(probe.get(path)) / BYTES_PER_KILOBYTE:,.1f} KB")


def _measure_approvals(client: TestClient, employees: list[EmployeeSchema]) -> None:
    """Only the approve call (execute + drift check) is timed."""
    requester, approver = ApiProbe(client, Role.HR_MANAGER), ApiProbe(client, Role.IT_ADMIN)
    durations: list[float] = []
    for employee in employees:
        request_path = f"/requests/{requester.create_offboarding(employee)}"
        requester.post(f"{request_path}/dry-run")
        requester.post(f"{request_path}/submit")
        started_at = perf_counter()
        approver.post(f"{request_path}/approve")
        durations.append(perf_counter() - started_at)
    _report("POST /requests/{id}/approve", median(durations))


def _measure_company(employee_count: int, policy_store_dir: Path) -> None:
    company = generate_company(employee_count)
    active = [employee for employee in company.employees if employee.status is EmployeeStatus.ACTIVE]
    # No API key: neither the explainer nor the agent may leave this machine.
    settings = Settings(openai_api_key=None, policy_store_dir=policy_store_dir, storage_backend=StorageBackend.MEMORY)
    container = build_service_container(TemplateRiskExplainer(), settings, company)
    _report("Full drift scan", _time_call(lambda: asyncio.run(container.facade.scan_drift())))

    app.dependency_overrides[get_service_container] = lambda: container
    client = TestClient(app)  # not entered: the startup scan was measured above
    probe = ApiProbe(client, Role.HR_MANAGER)
    for employee in active[: round(employee_count * REQUESTS_PER_EMPLOYEE)]:
        probe.create_offboarding(employee)
    for path in ("/employees", "/requests", "/alerts", "/audit-logs"):
        _measure_read(probe, path)
        _measure_read(probe, f"{path}?search={SEARCH_TEXT}")
    _measure_approvals(client, active[-APPROVAL_REPEATS:])
    _report("POST /agent/runs", _time_call(lambda: probe.post("/agent/runs", {"message": AGENT_MESSAGE})))
    _measure_read(probe, "/policy/versions/1/impact")
    app.dependency_overrides.clear()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--employees", type=int, nargs="+", default=DEFAULT_EMPLOYEE_COUNTS)
    for employee_count in parser.parse_args().employees:
        sys.stdout.write(f"\n{employee_count:,} employees\n")
        with tempfile.TemporaryDirectory() as policy_store_dir:
            _measure_company(employee_count, Path(policy_store_dir))


if __name__ == "__main__":
    main()
