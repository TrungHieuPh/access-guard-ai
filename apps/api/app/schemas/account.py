"""Internal, system-agnostic view of one permission. Every provisioner adapts to this shape."""

from pydantic import BaseModel, ConfigDict

from app.core.enums import ChangeAction, SystemType


class AccountPermissionSchema(BaseModel):
    model_config = ConfigDict(frozen=True)

    system: SystemType
    resource: str
    permission: str


class PlannedChangeSchema(BaseModel):
    model_config = ConfigDict(frozen=True)

    permission: AccountPermissionSchema
    action: ChangeAction
    note: str | None = None
