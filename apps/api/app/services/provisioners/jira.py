from typing import ClassVar

from app.core.enums import SystemType
from app.services.provisioners.adapter import SystemAccountAdapter
from app.services.provisioners.mock_base import InMemoryProvisioner


class JiraProvisioner(InMemoryProvisioner):
    """Mock Jira provisioner: only its identity differs, behaviour is shared (LSP)."""

    system_type: ClassVar[SystemType] = SystemType.JIRA
    adapter: ClassVar[SystemAccountAdapter] = SystemAccountAdapter(SystemType.JIRA, "project", "permission")
