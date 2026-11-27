"""tester.py — owned by Developer C. Stubs only."""
from fastapi import APIRouter, Depends
from ..deps import current_employee
from .. import models

router = APIRouter(prefix="/api", tags=["tester"])


@router.post("/tester/execute")
async def execute_request(employee: models.Employee = Depends(current_employee)):
    raise NotImplementedError


@router.get("/tester/template")
def get_template(
    api_id: str = None,
    endpoint_id: str = None,
    employee: models.Employee = Depends(current_employee),
):
    raise NotImplementedError


@router.post("/ai/discover")
async def discover(employee: models.Employee = Depends(current_employee)):
    raise NotImplementedError


@router.post("/ai/edge-cases")
async def edge_cases(employee: models.Employee = Depends(current_employee)):
    raise NotImplementedError


@router.get("/ai/status")
def ai_status(employee: models.Employee = Depends(current_employee)):
    raise NotImplementedError
