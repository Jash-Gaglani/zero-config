from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session
from . import models
from .db import get_db


def error(status_code: int, code: str, message: str, details: dict = None):
    raise HTTPException(status_code=status_code, detail={
        "error": {"code": code, "message": message, "details": details or {}}
    })


def current_employee(
    x_employee_aid: str = Header(None, alias="X-Employee-AID"),
    db: Session = Depends(get_db),
) -> models.Employee:
    if not x_employee_aid:
        error(401, "UNAUTHENTICATED", "Missing X-Employee-AID header")
    aid = x_employee_aid.strip().lower()
    emp = db.get(models.Employee, aid)
    if not emp:
        error(401, "UNAUTHENTICATED", f"Unknown employee AID: {aid}")
    return emp


def role_for(api: models.Api, aid: str, db: Session) -> str:
    if aid in (api.primary_owner_aid, api.secondary_owner_aid):
        return "OWNER"
    grant = db.get(models.WriteGrant, {"api_id": api.id, "aid": aid})
    if grant:
        return "WRITER"
    return "READER"


def get_active_api(api_id: str, db: Session) -> models.Api:
    api = db.get(models.Api, api_id)
    if not api:
        error(404, "NOT_FOUND", "API not found")
    if api.status == "DELETED":
        from .schemas import ApiTombstone
        hierarchy = build_hierarchy_ref(api, db)
        tombstone = ApiTombstone(
            id=api.id, name=api.name, hierarchy=hierarchy,
            deleted_at=api.deleted_at.isoformat() + "Z" if api.deleted_at else "",
            deleted_by_aid=api.deleted_by_aid or "",
            deletion_reason=api.deletion_reason or "",
        )
        raise HTTPExceptionWithBody(410, tombstone.model_dump())
    return api


class HTTPExceptionWithBody(Exception):
    def __init__(self, status_code: int, body: dict):
        self.status_code = status_code
        self.body = body


def build_hierarchy_ref(api: models.Api, db: Session):
    from .schemas import HierarchyRef
    project = db.get(models.Project, api.project_id)
    team = db.get(models.Team, project.team_id)
    org = db.get(models.Org, team.org_id)
    return HierarchyRef(
        org_id=org.id, org_name=org.name,
        team_id=team.id, team_name=team.name,
        project_id=project.id, project_name=project.name,
        path_string=f"{org.name} › {team.name} › {project.name}",
    )


def require_writer(api: models.Api, employee: models.Employee, db: Session):
    role = role_for(api, employee.aid, db)
    if role not in ("WRITER", "OWNER"):
        error(403, "FORBIDDEN", "Writer or owner access required")
    return role


def require_owner(api: models.Api, employee: models.Employee, db: Session):
    role = role_for(api, employee.aid, db)
    if role != "OWNER":
        error(403, "FORBIDDEN", "Owner access required")
    return role
