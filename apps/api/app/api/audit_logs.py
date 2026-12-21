from fastapi import APIRouter, Depends

from app.api.deps import AuditLogs, get_current_actor
from app.schemas.page import Page, PageParams
from app.schemas.request import AuditLogSchema

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"], dependencies=[Depends(get_current_actor)])


@router.get("")
async def list_audit_logs(audit_logs: AuditLogs, query: PageParams) -> Page[AuditLogSchema]:
    return await audit_logs.list_page(query)
