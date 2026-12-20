"""The AI risk explanation attached to a dry-run. Text only: it carries no decision."""

from pydantic import BaseModel, ConfigDict


class AiExplanationSchema(BaseModel):
    model_config = ConfigDict(frozen=True)

    summary: str
    recommendations: list[str]
    citations: list[str]
