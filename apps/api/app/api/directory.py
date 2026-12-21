from fastapi import APIRouter, Depends

from app.api.deps import Directory, get_current_actor
from app.schemas.page import Page, PageParams
from app.schemas.request import EmployeeSchema, JobRoleSchema

router = APIRouter(tags=["directory"], dependencies=[Depends(get_current_actor)])


@router.get("/roles")
async def list_roles(directory: Directory) -> list[JobRoleSchema]:
    return await directory.list_job_roles()


@router.get("/employees")
async def list_employees(directory: Directory, query: PageParams) -> Page[EmployeeSchema]:
    return await directory.list_employee_page(query)
