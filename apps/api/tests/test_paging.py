"""Lists stay small and searchable however many employees there are, and a request only checks its own person."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.deps import ServiceContainer, build_service_container, get_service_container
from app.core.config import Settings
from app.core.enums import (
    AgentOutcome,
    ClarificationCode,
    EmployeeStatus,
    RequestType,
    Role,
    StorageBackend,
    SystemType,
)
from app.core.security import Actor
from app.main import app
from app.schemas.account import AccountPermissionSchema
from app.schemas.page import DEFAULT_PAGE_LIMIT, MAX_PAGE_LIMIT, MAX_SEARCH_LENGTH, PageQuery
from app.schemas.request import CreateRequestInput, EmployeeSchema
from app.services.agent.toolbox import MAX_EMPLOYEE_MATCHES
from app.services.ai.risk_explainer import TemplateRiskExplainer
from app.services.repositories.paging import index_row, paginate
from app.services.seed import EMPLOYEES, HOLDINGS, OWNED_ASSETS, CompanyData
from tests.helpers import EVERYTHING, get_only_item

LIST_PATHS = ["/employees", "/requests", "/alerts", "/audit-logs", "/agent/runs", "/policy/versions"]
OFFBOARD_HUY = CreateRequestInput(type=RequestType.OFFBOARDING, employee_id="E003", reason="Nghỉ việc")
PAYROLL_RUN = AccountPermissionSchema(system=SystemType.ERP, resource="Payroll", permission="Run/Edit")


def _person(number: int, full_name: str) -> EmployeeSchema:
    return EmployeeSchema(
        id=f"N{number:04}",
        full_name=full_name,
        email=f"n{number}@example.com",
        department="Engineering",
        title="Software Engineer",
        status=EmployeeStatus.ACTIVE,
    )


@pytest.fixture
def client(container: ServiceContainer) -> Iterator[TestClient]:
    app.dependency_overrides[get_service_container] = lambda: container
    with TestClient(app) as test_client:
        token = test_client.post("/auth/login", json={"role": Role.IT_ADMIN}).json()["token"]
        test_client.headers["Authorization"] = f"Bearer {token}"
        yield test_client
    app.dependency_overrides.clear()


# ---- pure paging --------------------------------------------------------------
def test_pages_do_not_overlap_and_the_total_counts_every_match() -> None:
    rows = [index_row(_person(number, "Trần Bình"), "Trần Bình") for number in range(5)]

    first, last = paginate(rows, PageQuery(limit=2)), paginate(rows, PageQuery(limit=2, offset=4))

    assert [item.id for item in first.items] == ["N0000", "N0001"]
    assert [item.id for item in last.items] == ["N0004"]
    assert (first.total, last.total) == (5, 5)
    assert paginate(rows, PageQuery(offset=50)).items == []


@pytest.mark.parametrize("search", ["Đỗ Thu Hà", "do thu ha", "HÀ đỗ", "  ha  "])
def test_search_ignores_case_diacritics_and_word_order(search: str) -> None:
    rows = [index_row(_person(1, "Đỗ Thu Hà"), "Đỗ Thu Hà"), index_row(_person(2, "Lê Huy"), "Lê Huy")]

    assert [item.id for item in paginate(rows, PageQuery(search=search)).items] == ["N0001"]


def test_an_action_is_found_with_spaces_or_underscores() -> None:
    rows = [index_row(_person(1, "A"), "DRIFT_SCAN")]

    assert paginate(rows, PageQuery(search="drift scan")).total == 1
    assert paginate(rows, PageQuery(search="DRIFT_SCAN")).total == 1


def test_a_returned_row_is_a_copy() -> None:
    rows = [index_row(_person(1, "A"), "A")]

    paginate(rows, PageQuery()).items[0].full_name = "changed"

    assert rows[0].row.full_name == "A"


# ---- HTTP ---------------------------------------------------------------------
@pytest.mark.parametrize("path", LIST_PATHS)
def test_every_list_is_paged_and_bounded(client: TestClient, path: str) -> None:
    page = client.get(path).json()
    assert {"items", "total", "limit", "offset"} <= set(page)
    assert (page["limit"], page["offset"]) == (DEFAULT_PAGE_LIMIT, 0)

    assert client.get(path, params={"limit": MAX_PAGE_LIMIT}).status_code == 200
    for refused in (
        {"limit": 0},
        {"limit": MAX_PAGE_LIMIT + 1},
        {"offset": -1},
        {"search": "a" * (MAX_SEARCH_LENGTH + 1)},
    ):
        assert client.get(path, params=refused).status_code == 422
    assert client.get(path, params={"search": "khong-co-ket-qua"}).json()["total"] == 0


def test_employees_are_searched_on_the_server(client: TestClient) -> None:
    page = client.get("/employees", params={"search": "le minh chau", "limit": 1}).json()

    assert [employee["id"] for employee in page["items"]] == ["E002"]
    assert page["total"] == 1


def test_the_alert_summary_covers_the_company_not_the_page(client: TestClient) -> None:
    page = client.get("/alerts", params={"limit": 1, "search": "E005"}).json()

    assert [alert["employee"]["id"] for alert in page["items"]] == ["E005"]
    assert page["summary"] == {"open_ghost_accounts": 2, "open_excess_access": 1, "open_critical": 1}


# ---- alerts and the scan of one person --------------------------------------------
async def _offboard_huy(container: ServiceContainer, hr_manager: Actor, it_admin: Actor) -> str:
    request = await container.facade.create_request(OFFBOARD_HUY, actor=hr_manager)
    await container.facade.preview_dry_run(request.id, actor=hr_manager)
    await container.facade.submit_request(request.id, actor=hr_manager)
    await container.facade.approve_and_execute(request.id, actor=it_admin)
    return request.id


async def test_open_alerts_come_before_resolved_ones(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    ghost = (await container.facade.list_alerts(PageQuery(search="E004"))).items[0]
    request = await container.facade.remediate_alert(ghost.id, actor=hr_manager)
    await container.facade.preview_dry_run(request.id, actor=hr_manager)
    await container.facade.submit_request(request.id, actor=hr_manager)
    await container.facade.approve_and_execute(request.id, actor=it_admin)

    page = await container.facade.list_alerts(EVERYTHING)

    assert [alert.employee.id for alert in page.items] == ["E005", "E004", "E004"]
    assert page.summary.open_ghost_accounts == 0


async def test_a_request_rescans_only_its_own_person(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = (await container.facade.list_alerts(EVERYTHING)).items

    async def refuse_full_read() -> list[EmployeeSchema]:
        raise AssertionError("a single request must not read the whole company")

    monkeypatch.setattr(container.directory, "list_employees", refuse_full_read)
    request_id = await _offboard_huy(container, hr_manager, it_admin)
    await container.facade.rollback_request(request_id, actor=it_admin)

    assert (await container.facade.list_alerts(EVERYTHING)).items == before


async def test_a_change_made_outside_the_app_is_found_by_the_next_full_scan(
    container: ServiceContainer, hr_manager: Actor, it_admin: Actor
) -> None:
    erp = container.facade.provisioner_factory.create(SystemType.ERP)
    await erp.grant("E002", PAYROLL_RUN)

    await _offboard_huy(container, hr_manager, it_admin)
    assert (await container.facade.list_alerts(PageQuery(search="E002"))).total == 0

    await container.facade.scan_drift()
    assert (await container.facade.list_alerts(PageQuery(search="E002"))).total == 1


# ---- agent ----------------------------------------------------------------------
async def test_the_agent_asks_with_a_short_list_when_many_people_share_a_name(
    tmp_path: Path, hr_manager: Actor
) -> None:
    namesakes = [_person(number, "Trần Văn Bình") for number in range(MAX_EMPLOYEE_MATCHES + 5)]
    company = CompanyData([*EMPLOYEES, *namesakes], HOLDINGS, OWNED_ASSETS)
    # Its own generated company: only the in-memory store takes one, whatever TEST_DATABASE_URL says.
    settings = Settings(openai_api_key=None, policy_store_dir=tmp_path, storage_backend=StorageBackend.MEMORY)
    container = build_service_container(TemplateRiskExplainer(), settings, company)

    run = await container.agent.run("Trần Văn Bình nghỉ việc", actor=hr_manager)

    item = get_only_item(run)
    assert item.outcome is AgentOutcome.NEEDS_CLARIFICATION
    assert item.clarification is not None
    assert item.clarification.code is ClarificationCode.EMPLOYEE_AMBIGUOUS
    assert len(item.clarification.employee_options) == MAX_EMPLOYEE_MATCHES
