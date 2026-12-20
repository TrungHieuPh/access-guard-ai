"""Demo data: HR directory, role baselines (policies/role-access.md), current holdings and owned assets.

Mirrors apps/web/src/lib/mock/seed.ts so the UI shows the same scenarios against the real API.
"""

from app.core.enums import EmployeeStatus, ImpactKind, Role, SystemType
from app.schemas.account import AccountPermissionSchema
from app.schemas.request import EmployeeSchema, JobRoleSchema
from app.services.provisioners.factory import MOCK_PROVISIONER_CLASSES
from app.services.provisioners.mock_store import MockSystemStore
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


_SOFTWARE_ENGINEER_BASE: PermissionSet = frozenset(
    {
        _perm(GWS, "Account", "User"),
        _perm(GWS, "Group eng@", "Member"),
        _perm(GWS, "Shared Drive Engineering", "Editor"),
        _perm(GITHUB, "Org acme", "Member"),
        _perm(GITHUB, "Team engineering", "Write"),
    }
)

SOFTWARE_ENGINEER = _role("Engineering", "Software Engineer")
TECH_LEAD = _role("Engineering", "Tech Lead")
ACCOUNTANT = _role("Finance", "Accountant")
FINANCE_MANAGER = _role("Finance", "Finance Manager")
HR_SPECIALIST = _role("HR", "HR Specialist")
IT_ADMINISTRATOR = _role("IT", "IT Administrator")

ROLE_BASELINES: dict[JobRoleSchema, PermissionSet] = {
    SOFTWARE_ENGINEER: _SOFTWARE_ENGINEER_BASE | {_perm(JIRA, "Project ENG", "Developer")},
    TECH_LEAD: _SOFTWARE_ENGINEER_BASE
    | {_perm(GITHUB, "Product repos", "Maintain"), _perm(JIRA, "Project ENG", "Project Admin")},
    ACCOUNTANT: frozenset(
        {
            _perm(GWS, "Account", "User"),
            _perm(GWS, "Group finance@", "Member"),
            _perm(GWS, "Shared Drive Finance", "Editor"),
            _perm(JIRA, "Project FIN", "User"),
            _perm(ERP, "AP", "Create Vendor Invoice"),
        }
    ),
    FINANCE_MANAGER: frozenset(
        {
            _perm(GWS, "Account", "User"),
            _perm(GWS, "Group finance@", "Member"),
            _perm(GWS, "Group managers@", "Member"),
            _perm(GWS, "Shared Drive Finance", "Manager"),
            _perm(JIRA, "Project FIN", "Project Admin"),
            _perm(ERP, "AP", "Approve Payment"),
            _perm(ERP, "GL", "View Reports"),
        }
    ),
    HR_SPECIALIST: frozenset(
        {
            _perm(GWS, "Account", "User"),
            _perm(GWS, "Group hr@", "Member"),
            _perm(GWS, "Shared Drive HR-Confidential", "Editor"),
            _perm(JIRA, "Project HR", "User"),
            _perm(ERP, "HR", "Employee Record Edit"),
            _perm(ERP, "Payroll", "View"),
        }
    ),
    IT_ADMINISTRATOR: frozenset(
        {
            _perm(GWS, "Account", "User"),
            _perm(GWS, "Admin Console", "User Management Admin"),
            _perm(GITHUB, "Org acme", "Owner"),
            _perm(JIRA, "JIRA", "Administrator"),
            _perm(ERP, "Admin", "User Admin"),
        }
    ),
}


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


def build_seeded_system_store() -> MockSystemStore:
    """Writes HOLDINGS into the store using each system's own raw field names (via its adapter)."""
    store = MockSystemStore()
    for provisioner_class in MOCK_PROVISIONER_CLASSES:
        adapter = provisioner_class.adapter
        for employee_id, permissions in HOLDINGS.items():
            owned = sorted(
                (p for p in permissions if p.system is adapter.system_type), key=lambda p: (p.resource, p.permission)
            )
            store.replace_raw_accounts(adapter.system_type, employee_id, [adapter.to_raw_account(p) for p in owned])
    return store


def build_seeded_directory() -> InMemoryDirectoryRepository:
    return InMemoryDirectoryRepository([employee.model_copy() for employee in EMPLOYEES], ROLE_BASELINES, OWNED_ASSETS)
