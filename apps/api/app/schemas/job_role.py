from pydantic import BaseModel, ConfigDict


class JobRoleSchema(BaseModel):
    model_config = ConfigDict(frozen=True)

    department: str
    title: str
