"""Submits or approves several requests in one go.

A batch is only a shortcut for the same single-request actions: each request is checked, audited and reported on its
own, and one that fails does not stop the others.
"""

import asyncio
from collections.abc import Awaitable, Callable, Collection, Sequence

from app.core.enums import RequestStatus, Severity
from app.core.exceptions import DomainError, InvalidRequestError, PermissionDeniedError, SodConflictBlockedError
from app.core.security import Actor
from app.schemas.request import AccessRequestSchema
from app.schemas.request_batch import RequestBatchResultSchema
from app.services.provisioning_facade import ProvisioningFacade

# Every dry-run may ask the LLM for an explanation.
MAX_PARALLEL_DRY_RUNS = 5


def _list_rule_ids(access_request: AccessRequestSchema, severities: Collection[Severity]) -> list[str]:
    violations = access_request.dry_run.sod_violations if access_request.dry_run else []
    return [violation.rule_id for violation in violations if violation.severity in severities]


async def _run_one(request_id: str, action: Callable[[str], Awaitable[None]]) -> RequestBatchResultSchema:
    try:
        await action(request_id)
    except PermissionDeniedError:
        raise  # about the actor, not about this request
    except DomainError as error:
        return RequestBatchResultSchema(request_id=request_id, is_successful=False, error=str(error))
    return RequestBatchResultSchema(request_id=request_id, is_successful=True)


class RequestBatchService:
    def __init__(self, facade: ProvisioningFacade) -> None:
        self._facade = facade

    async def submit(self, request_ids: Sequence[str], *, actor: Actor) -> list[RequestBatchResultSchema]:
        """DRAFT -> dry-run -> PENDING_HITL. A request with a CRITICAL conflict stops after its dry-run."""
        slots = asyncio.Semaphore(MAX_PARALLEL_DRY_RUNS)

        async def submit_one(request_id: str) -> None:
            async with slots:
                await self._submit_one(request_id, actor)

        return list(await asyncio.gather(*(_run_one(request_id, submit_one) for request_id in request_ids)))

    async def _submit_one(self, request_id: str, actor: Actor) -> None:
        access_request = await self._facade.get_request(request_id)
        if access_request.status is RequestStatus.DRAFT:
            access_request = await self._facade.preview_dry_run(request_id, actor=actor)
        if rule_ids := _list_rule_ids(access_request, {Severity.CRITICAL}):
            raise SodConflictBlockedError(f"Xung đột CRITICAL ({', '.join(rule_ids)}) nên chưa gửi duyệt.")
        await self._facade.submit_request(request_id, actor=actor)

    async def approve(self, request_ids: Sequence[str], *, actor: Actor) -> list[RequestBatchResultSchema]:
        """One after the other: each approval changes the systems. Only for requests without any SoD conflict."""

        async def approve_one(request_id: str) -> None:
            await self._approve_one(request_id, actor)

        return [await _run_one(request_id, approve_one) for request_id in request_ids]

    async def _approve_one(self, request_id: str, actor: Actor) -> None:
        access_request = await self._facade.get_request(request_id)
        if rule_ids := _list_rule_ids(access_request, set(Severity)):
            raise InvalidRequestError(f"Có cảnh báo SoD ({', '.join(rule_ids)}): cần mở yêu cầu và duyệt riêng.")
        await self._facade.approve_and_execute(request_id, actor=actor)
