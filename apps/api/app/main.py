from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import agent, alerts, audit_logs, auth, directory, policy, requests
from app.api.deps import get_service_container
from app.api.errors import register_exception_handlers
from app.core.config import get_settings

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Open the stores, then run the first drift scan so the audit log and alerts reflect the current state."""
    build_container = app.dependency_overrides.get(get_service_container, get_service_container)
    container = build_container()
    await container.start()
    try:
        await container.facade.scan_drift()
        yield
    finally:
        await container.stop()


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

for module in (auth, directory, requests, alerts, audit_logs, agent, policy):
    app.include_router(module.router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
