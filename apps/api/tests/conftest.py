from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from app.api.deps import ServiceContainer, build_service_container
from app.core.enums import Role, StorageBackend
from app.core.security import Actor
from app.services.ai.risk_explainer import TemplateRiskExplainer
from app.services.seed import DEMO_USERS
from tests.postgres import build_test_settings, wipe_database


def _actor(role: Role) -> Actor:
    user_id, name = DEMO_USERS[role]
    return Actor(user_id=user_id, name=name, role=role)


@pytest.fixture
async def container(tmp_path: Path) -> AsyncIterator[ServiceContainer]:
    """Fresh seeded services per test, after the startup drift scan (as in the app).

    The template explainer and the missing API key keep tests offline (no LLM call).
    With TEST_DATABASE_URL set, the stores are PostgreSQL, emptied before each test (see tests/postgres.py).
    """
    settings = build_test_settings(tmp_path)
    if settings.storage_backend is StorageBackend.POSTGRES:
        await wipe_database(settings)
    services = build_service_container(TemplateRiskExplainer(), settings)
    await services.start()
    await services.facade.scan_drift()
    yield services
    await services.stop()


@pytest.fixture
def hr_manager() -> Actor:
    return _actor(Role.HR_MANAGER)


@pytest.fixture
def it_admin() -> Actor:
    return _actor(Role.IT_ADMIN)
