from fastapi import APIRouter

from app.core.security import create_access_token
from app.schemas.request import LoginInput, SessionSchema
from app.services.seed import DEMO_USERS

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
async def login(login_input: LoginInput) -> SessionSchema:
    """Demo login: picks the seeded user of the chosen role. No password until real identity is wired in."""
    user_id, name = DEMO_USERS[login_input.role]
    token = create_access_token(user_id, login_input.role, name)
    return SessionSchema(token=token, role=login_input.role, name=name)
