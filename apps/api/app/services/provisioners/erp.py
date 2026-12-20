from typing import ClassVar

from app.core.enums import SystemType
from app.services.provisioners.adapter import SystemAccountAdapter
from app.services.provisioners.mock_base import InMemoryProvisioner


class ErpProvisioner(InMemoryProvisioner):
    """Mock ERP provisioner: only its identity differs, behaviour is shared (LSP)."""

    system_type: ClassVar[SystemType] = SystemType.ERP
    adapter: ClassVar[SystemAccountAdapter] = SystemAccountAdapter(SystemType.ERP, "module", "privilege")
