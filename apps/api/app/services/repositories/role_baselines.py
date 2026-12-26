"""Job roles and their permission baselines, read from the rules in force. Shared by every directory store."""

from app.core.exceptions import NotFoundError
from app.schemas.account import AccountPermissionSchema
from app.schemas.request import JobRoleSchema
from app.services.repositories import ActivePolicySource


class RoleBaselineLookup:
    def __init__(self, policy_source: ActivePolicySource) -> None:
        self._policy_source = policy_source

    def list_job_roles(self) -> list[JobRoleSchema]:
        baselines = self._policy_source.get_active_policy().role_baselines
        return [baseline.job_role for baseline in baselines if baseline.is_enabled]

    def get_role_baseline(self, job_role: JobRoleSchema) -> frozenset[AccountPermissionSchema]:
        baseline = self._policy_source.get_active_policy().permissions_by_role().get(job_role)
        if baseline is None:
            message = f"Không có baseline quyền cho vai trò {job_role.department}/{job_role.title}."
            same_title = [role for role in self.list_job_roles() if role.title == job_role.title]
            if same_title:
                message += f" Chức danh này thuộc phòng ban: {', '.join(role.department for role in same_title)}."
            raise NotFoundError(message)
        return baseline
