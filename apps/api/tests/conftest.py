from pathlib import Path

import pytest

from app.api.deps import ServiceContainer, build_service_container
from app.core.config import Settings
from app.core.enums import Role
from app.core.security import Actor
from app.services.ai.risk_explainer import TemplateRiskExplainer
from app.services.seed import DEMO_USERS


def _actor(role: Role) -> Actor:
    user_id, name = DEMO_USERS[role]
    return Actor(user_id=user_id, name=name, role=role)


@pytest.fixture
async def container(tmp_path: Path) -> ServiceContainer:
    """Fresh seeded services per test, after the startup drift scan (as in the app).

    The template explainer and the missing API key keep tests offline (no LLM call).
    """
    services = build_service_container(
        TemplateRiskExplainer(), Settings(openai_api_key=None, policy_store_dir=tmp_path)
    )
    await services.facade.scan_drift()
    return services


@pytest.fixture
def hr_manager() -> Actor:
    return _actor(Role.HR_MANAGER)


@pytest.fixture
def it_admin() -> Actor:
    return _actor(Role.IT_ADMIN)
