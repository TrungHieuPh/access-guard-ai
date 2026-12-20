import pytest

from app.api.deps import ServiceContainer, build_service_container
from app.core.enums import Role
from app.core.security import Actor
from app.services.ai.risk_explainer import TemplateRiskExplainer
from app.services.seed import DEMO_USERS


def _actor(role: Role) -> Actor:
    user_id, name = DEMO_USERS[role]
    return Actor(user_id=user_id, name=name, role=role)


@pytest.fixture
def container() -> ServiceContainer:
    """Fresh seeded services per test. The template explainer keeps tests offline (no LLM call)."""
    return build_service_container(TemplateRiskExplainer())


@pytest.fixture
def hr_manager() -> Actor:
    return _actor(Role.HR_MANAGER)


@pytest.fixture
def it_admin() -> Actor:
    return _actor(Role.IT_ADMIN)
