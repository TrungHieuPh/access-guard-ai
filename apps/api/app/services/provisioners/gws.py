from typing import ClassVar

from app.core.enums import SystemType
from app.services.provisioners.adapter import SystemAccountAdapter
from app.services.provisioners.mock_base import InMemoryProvisioner


class GwsProvisioner(InMemoryProvisioner):
    """Mock Google Workspace provisioner: only its identity differs, behaviour is shared (LSP)."""

    system_type: ClassVar[SystemType] = SystemType.GOOGLE_WORKSPACE
    adapter: ClassVar[SystemAccountAdapter] = SystemAccountAdapter(SystemType.GOOGLE_WORKSPACE, "group", "role")
