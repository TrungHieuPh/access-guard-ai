"""A section of a policy document, as the policy search returns it to the agent and the risk explainer."""

from pydantic import BaseModel, ConfigDict

from app.core.enums import PolicyDocument, PolicySearchMethod


class PolicyPassageSchema(BaseModel):
    model_config = ConfigDict(frozen=True)

    document: PolicyDocument
    heading: str
    content: str
    score: float
    """Higher is closer to the query. Only comparable within one search, never across methods."""
    method: PolicySearchMethod

    @property
    def citation(self) -> str:
        return f"{self.document} § {self.heading}"
