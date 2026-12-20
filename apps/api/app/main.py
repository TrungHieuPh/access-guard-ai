from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import alerts, audit_logs, auth, directory, requests
from app.api.errors import register_exception_handlers
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

for module in (auth, directory, requests, alerts, audit_logs):
    app.include_router(module.router)


@app.get("/health", tags=["health"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
