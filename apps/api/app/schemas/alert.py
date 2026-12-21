"""API contract for drift alerts. Keep in step with DriftAlert in apps/web/src/lib/types.ts."""

from datetime import datetime

from pydantic import BaseModel

from app.core.enums import AlertStatus, DriftKind, Severity, SystemType
from app.schemas.request import EmployeeSchema


class DriftAlertSchema(BaseModel):
    id: str
    kind: DriftKind
    severity: Severity
    employee: EmployeeSchema
    system: SystemType
    detail: str
    detected_at: datetime
    status: AlertStatus
    remediation_request_id: str | None = None

    @property
    def is_open(self) -> bool:
        return self.status is not AlertStatus.RESOLVED
