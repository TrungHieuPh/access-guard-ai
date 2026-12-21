"""Pure rule: what the HR record looks like once a request has been executed."""

from app.core.enums import EmployeeStatus, RequestType
from app.schemas.job_role import JobRoleSchema
from app.schemas.request import EmployeeSchema


def resolve_employee_after_execution(
    employee: EmployeeSchema, request_type: RequestType, to_role: JobRoleSchema | None
) -> EmployeeSchema:
    """Offboarding ends the employment and keeps the last role; onboarding and transfer move to the target role."""
    if request_type is RequestType.OFFBOARDING:
        return employee.model_copy(update={"status": EmployeeStatus.TERMINATED})
    if to_role is None:
        return employee
    return employee.model_copy(
        update={"department": to_role.department, "title": to_role.title, "status": EmployeeStatus.ACTIVE}
    )
