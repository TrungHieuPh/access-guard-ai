"""Demo data: HR directory, current holdings and owned assets.

Mirrors apps/web/src/lib/mock/seed.ts so the UI shows the same scenarios against the real API.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from app.core.enums import EmployeeStatus, ImpactKind, Role, SystemType
from app.schemas.account import AccountPermissionSchema
from app.schemas.request import EmployeeSchema, JobRoleSchema
from app.services.policy_catalog import get_seed_policy
from app.services.provisioners.factory import MOCK_PROVISIONER_CLASSES
from app.services.provisioners.mock_store import MockSystemStore
from app.services.repositories import ActivePolicySource
from app.services.repositories.in_memory import InMemoryDirectoryRepository
from app.services.rule_engine.blast_radius import ImpactedResource

GWS, GITHUB, JIRA, ERP = SystemType.GOOGLE_WORKSPACE, SystemType.GITHUB, SystemType.JIRA, SystemType.ERP

PermissionSet = frozenset[AccountPermissionSchema]

DEMO_USERS: dict[Role, tuple[str, str]] = {
    Role.HR_MANAGER: ("U-HR-01", "Trần Thu Hằng (HR Manager)"),
    Role.IT_ADMIN: ("U-IT-01", "Phan Đức Long (IT Admin)"),
}


def _perm(system: SystemType, resource: str, permission: str) -> AccountPermissionSchema:
    return AccountPermissionSchema(system=system, resource=resource, permission=permission)


def _role(department: str, title: str) -> JobRoleSchema:
    return JobRoleSchema(department=department, title=title)


SOFTWARE_ENGINEER = _role("Engineering", "Software Engineer")
TECH_LEAD = _role("Engineering", "Tech Lead")
ACCOUNTANT = _role("Finance", "Accountant")
FINANCE_MANAGER = _role("Finance", "Finance Manager")
HR_SPECIALIST = _role("HR", "HR Specialist")
IT_ADMINISTRATOR = _role("IT", "IT Administrator")
QA_ENGINEER = _role("Engineering", "QA Engineer")
SALES_EXECUTIVE = _role("Sales", "Sales Executive")

# What people were given in the past; the baselines in force come from the policy repository.
ROLE_BASELINES: dict[JobRoleSchema, PermissionSet] = get_seed_policy().permissions_by_role()


def _employee(
    employee_id: str,
    full_name: str,
    email: str,
    job_role: JobRoleSchema,
    status: EmployeeStatus = EmployeeStatus.ACTIVE,
) -> EmployeeSchema:
    return EmployeeSchema(
        id=employee_id,
        full_name=full_name,
        email=email,
        department=job_role.department,
        title=job_role.title,
        status=status,
    )


EMPLOYEES: list[EmployeeSchema] = [
    _employee("E001", "Nguyễn Văn An", "an.nguyen@acme.vn", SOFTWARE_ENGINEER),
    _employee("E002", "Lê Minh Châu", "chau.le@acme.vn", ACCOUNTANT),
    _employee("E003", "Hoàng Gia Huy", "huy.hoang@acme.vn", SOFTWARE_ENGINEER),
    _employee("E004", "Võ Thanh Tùng", "tung.vo@acme.vn", TECH_LEAD, EmployeeStatus.TERMINATED),
    _employee("E005", "Phạm Thu Hà", "ha.pham@acme.vn", HR_SPECIALIST),
    # Five people with the same name: the agent must ask which one is meant, never pick.
    _employee("E006", "Nguyễn Minh Quân", "quan.nguyen@acme.vn", SOFTWARE_ENGINEER),
    _employee("E007", "Nguyễn Minh Quân", "quan.nguyen2@acme.vn", ACCOUNTANT),
    _employee("E008", "Nguyễn Minh Quân", "quan.nguyen3@acme.vn", SALES_EXECUTIVE),
    _employee("E009", "Nguyễn Minh Quân", "quan.nguyen4@acme.vn", QA_ENGINEER),
    _employee("E010", "Nguyễn Minh Quân", "quan.nguyen5@acme.vn", SOFTWARE_ENGINEER, EmployeeStatus.TERMINATED),
]

# What each employee actually holds today in the four mock systems.
HOLDINGS: dict[str, PermissionSet] = {
    "E001": frozenset(),  # new hire, nothing provisioned yet
    "E002": ROLE_BASELINES[ACCOUNTANT],
    "E003": ROLE_BASELINES[SOFTWARE_ENGINEER],
    # Terminated; Google Workspace was suspended but GitHub and Jira were missed (ghost account).
    "E004": frozenset(
        {
            _perm(GITHUB, "Org acme", "Member"),
            _perm(GITHUB, "Product repos", "Maintain"),
            _perm(JIRA, "Project ENG", "Project Admin"),
        }
    ),
    # Payroll Run/Edit was granted "temporarily" during year-end closing and never removed (drift).
    "E005": ROLE_BASELINES[HR_SPECIALIST] | {_perm(ERP, "Payroll", "Run/Edit")},
    "E006": ROLE_BASELINES[SOFTWARE_ENGINEER],
    "E007": ROLE_BASELINES[ACCOUNTANT],
    "E008": ROLE_BASELINES[SALES_EXECUTIVE],
    "E009": ROLE_BASELINES[QA_ENGINEER],
    "E010": frozenset(),  # terminated and fully revoked
}

# Resources owned by or assigned to each employee: the raw input for blast radius.
OWNED_ASSETS: dict[str, list[ImpactedResource]] = {
    "E002": [
        ImpactedResource(ERP, ImpactKind.ERP_DOCUMENT, "3 hóa đơn nhà cung cấp đang nháp", "INV-2026-1187, 1192, 1201"),
        ImpactedResource(JIRA, ImpactKind.TICKET, "FIN-112", "Đối soát công nợ Q4 (In Progress)"),
        ImpactedResource(GWS, ImpactKind.DRIVE, "AP Reconciliation 2026", "Owner, chia sẻ với 6 người"),
    ],
    "E003": [
        ImpactedResource(GITHUB, ImpactKind.REPO, "acme/payments-service", "Admin duy nhất"),
        ImpactedResource(GITHUB, ImpactKind.PULL_REQUEST, "payments-service#482", "Refactor retry logic, chờ review"),
        ImpactedResource(GITHUB, ImpactKind.PULL_REQUEST, "web-app#1310", "Fix checkout timeout, draft"),
        ImpactedResource(JIRA, ImpactKind.TICKET, "ENG-2201, ENG-2207, ENG-2215, ENG-2230", "4 ticket chưa Done"),
        ImpactedResource(GWS, ImpactKind.DRIVE, "Payments design docs", "Owner, 14 file"),
        ImpactedResource(GWS, ImpactKind.CALENDAR, "Weekly payments sync", "Organizer, 8 người tham dự"),
    ],
    "E004": [
        ImpactedResource(GITHUB, ImpactKind.REPO, "acme/infra-terraform", "Maintain"),
        ImpactedResource(JIRA, ImpactKind.TICKET, "ENG-1980", "Vẫn assign dù đã nghỉ"),
    ],
}


@dataclass(frozen=True)
class CompanyData:
    """Everything the in-memory stores start with. The benchmark swaps in a generated company."""

    employees: list[EmployeeSchema]
    holdings: Mapping[str, PermissionSet]
    owned_assets: Mapping[str, list[ImpactedResource]]


DEMO_COMPANY = CompanyData(EMPLOYEES, HOLDINGS, OWNED_ASSETS)


def build_seeded_system_store(company: CompanyData = DEMO_COMPANY) -> MockSystemStore:
    """Writes the holdings into the store using each system's own raw field names (via its adapter)."""
    store = MockSystemStore()
    for provisioner_class in MOCK_PROVISIONER_CLASSES:
        adapter = provisioner_class.adapter
        for employee_id, permissions in company.holdings.items():
            owned = sorted(
                (p for p in permissions if p.system is adapter.system_type), key=lambda p: (p.resource, p.permission)
            )
            store.replace_raw_accounts(adapter.system_type, employee_id, [adapter.to_raw_account(p) for p in owned])
    return store


def build_seeded_directory(
    policy_source: ActivePolicySource, company: CompanyData = DEMO_COMPANY
) -> InMemoryDirectoryRepository:
    employees = [employee.model_copy() for employee in company.employees]
    return InMemoryDirectoryRepository(employees, policy_source, company.owned_assets)
