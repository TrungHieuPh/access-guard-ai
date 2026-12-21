"""Drift alert routes: list ghost account / access drift alerts and turn one into a remediation request."""

from fastapi import APIRouter, Depends, status

from app.api.deps import CurrentActor, Facade, get_current_actor
from app.schemas.alert import DriftAlertPageSchema
from app.schemas.page import PageParams
from app.schemas.request import AccessRequestSchema

router = APIRouter(prefix="/alerts", tags=["alerts"], dependencies=[Depends(get_current_actor)])


@router.get("")
async def list_alerts(facade: Facade, query: PageParams) -> DriftAlertPageSchema:
    return await facade.list_alerts(query)


@router.post("/{alert_id}/remediate", status_code=status.HTTP_201_CREATED)
async def remediate_alert(alert_id: str, facade: Facade, actor: CurrentActor) -> AccessRequestSchema:
    return await facade.remediate_alert(alert_id, actor=actor)
