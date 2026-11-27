from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from typing import Optional
from .. import models, schemas
from ..db import get_db
from ..deps import current_employee, get_active_api, role_for, build_hierarchy_ref, error
from ..services import spec_utils

router = APIRouter(prefix="/api", tags=["catalog"])


@router.get("/employees", response_model=list[schemas.EmployeeOut])
def list_employees(db: Session = Depends(get_db)):
    emps = db.query(models.Employee).order_by(models.Employee.aid).all()
    return [schemas.EmployeeOut(**{c: getattr(e, c) for c in ["aid", "name", "email", "title", "persona"]}) for e in emps]


@router.get("/me")
def get_me(employee: models.Employee = Depends(current_employee), db: Session = Depends(get_db)):
    apis = db.query(models.Api).filter(models.Api.status != "DELETED").all()
    owned = [a.id for a in apis if employee.aid in (a.primary_owner_aid, a.secondary_owner_aid)]
    grants = db.query(models.WriteGrant).filter(models.WriteGrant.aid == employee.aid).all()
    writable = list(set(owned + [g.api_id for g in grants]))
    watch_count = db.query(models.Watch).filter(models.Watch.aid == employee.aid).count()
    return {
        "employee": schemas.EmployeeOut(aid=employee.aid, name=employee.name, email=employee.email, title=employee.title, persona=employee.persona),
        "watch_count": watch_count,
        "owned_api_ids": owned,
        "writable_api_ids": writable,
    }


@router.get("/tree", response_model=list[schemas.TreeOrg])
def get_tree(db: Session = Depends(get_db), employee: models.Employee = Depends(current_employee)):
    orgs = db.query(models.Org).all()
    result = []
    for org in orgs:
        teams_out = []
        for team in db.query(models.Team).filter(models.Team.org_id == org.id).all():
            projects_out = []
            for project in db.query(models.Project).filter(models.Project.team_id == team.id).all():
                apis = db.query(models.Api).filter(
                    models.Api.project_id == project.id, models.Api.status != "DELETED"
                ).all()
                projects_out.append(schemas.TreeProject(
                    id=project.id, name=project.name,
                    apis=[schemas.TreeApi(id=a.id, name=a.name, version=a.version, status=a.status) for a in apis],
                ))
            teams_out.append(schemas.TreeTeam(id=team.id, name=team.name, projects=projects_out))
        result.append(schemas.TreeOrg(id=org.id, name=org.name, teams=teams_out))
    return result


@router.get("/orgs/{org_id}")
def get_org(org_id: str, db: Session = Depends(get_db), employee: models.Employee = Depends(current_employee)):
    org = db.get(models.Org, org_id)
    if not org:
        error(404, "NOT_FOUND", "Org not found")
    teams = db.query(models.Team).filter(models.Team.org_id == org_id).all()
    return {"id": org.id, "name": org.name, "description": org.description,
            "children": [{"id": t.id, "name": t.name, "kind": "team"} for t in teams]}


@router.get("/teams/{team_id}")
def get_team(team_id: str, db: Session = Depends(get_db), employee: models.Employee = Depends(current_employee)):
    team = db.get(models.Team, team_id)
    if not team:
        error(404, "NOT_FOUND", "Team not found")
    projects = db.query(models.Project).filter(models.Project.team_id == team_id).all()
    return {"id": team.id, "name": team.name, "description": team.description,
            "children": [{"id": p.id, "name": p.name, "kind": "project"} for p in projects]}


@router.get("/projects/{project_id}")
def get_project(project_id: str, db: Session = Depends(get_db), employee: models.Employee = Depends(current_employee)):
    project = db.get(models.Project, project_id)
    if not project:
        error(404, "NOT_FOUND", "Project not found")
    apis = db.query(models.Api).filter(models.Api.project_id == project_id, models.Api.status != "DELETED").all()
    children = [_api_summary(a, db) for a in apis]
    return {"id": project.id, "name": project.name, "description": project.description, "children": children}


def _api_summary(api: models.Api, db: Session) -> schemas.ApiSummary:
    spec = api.spec or {}
    endpoints = spec.get("endpoints", [])
    content_types = set()
    for ep in endpoints:
        if ep.get("request"):
            content_types.add(ep["request"]["content_type"])
        for r in ep.get("responses", []):
            if r.get("body"):
                content_types.add(r["body"]["content_type"])
    return schemas.ApiSummary(
        id=api.id, name=api.name, slug=api.slug, version=api.version, status=api.status,
        project_id=api.project_id, primary_owner_aid=api.primary_owner_aid, secondary_owner_aid=api.secondary_owner_aid,
        updated_at=schemas.to_iso(api.updated_at), updated_by_aid=api.updated_by_aid,
        endpoint_count=len(endpoints), content_types=list(content_types),
    )


@router.get("/apis", response_model=list[schemas.ApiSummary])
def list_apis(
    q: Optional[str] = None, project_id: Optional[str] = None,
    owner_aid: Optional[str] = None, watching: Optional[bool] = None,
    db: Session = Depends(get_db), employee: models.Employee = Depends(current_employee),
):
    query = db.query(models.Api).filter(models.Api.status != "DELETED")
    if project_id:
        query = query.filter(models.Api.project_id == project_id)
    if owner_aid:
        query = query.filter(
            (models.Api.primary_owner_aid == owner_aid) | (models.Api.secondary_owner_aid == owner_aid)
        )
    if q:
        from sqlalchemy import func
        query = query.filter(func.lower(models.Api.name).like(f"%{q.lower()}%"))
    apis = query.all()
    if watching:
        watched_ids = {w.api_id for w in db.query(models.Watch).filter(models.Watch.aid == employee.aid).all()}
        apis = [a for a in apis if a.id in watched_ids]
    return [_api_summary(a, db) for a in apis]


def _capabilities(api: models.Api, employee: models.Employee, db: Session) -> schemas.Capabilities:
    role = role_for(api, employee.aid, db)
    is_watching = db.get(models.Watch, {"api_id": api.id, "aid": employee.aid}) is not None
    not_deleted = api.status != "DELETED"
    return schemas.Capabilities(
        can_edit=role in ("WRITER", "OWNER") and not_deleted,
        can_manage_access=role == "OWNER",
        can_reassign_owners=role == "OWNER",
        can_deprecate=role == "OWNER" and api.status == "ACTIVE",
        can_delete=role == "OWNER",
        is_watching=is_watching,
    )


def _api_detail(api: models.Api, employee: models.Employee, db: Session) -> schemas.ApiDetail:
    doc = spec_utils.api_document_from_row(api)
    hierarchy = build_hierarchy_ref(api, db)
    primary = db.get(models.Employee, api.primary_owner_aid)
    secondary = db.get(models.Employee, api.secondary_owner_aid)
    watcher_count = db.query(models.Watch).filter(models.Watch.api_id == api.id).count()
    role = role_for(api, employee.aid, db)
    return schemas.ApiDetail(
        id=api.id, slug=api.slug, status=api.status, revision=api.revision,
        hierarchy=hierarchy, document=doc,
        primary_owner=schemas.EmployeeOut(aid=primary.aid, name=primary.name, email=primary.email, title=primary.title, persona=primary.persona),
        secondary_owner=schemas.EmployeeOut(aid=secondary.aid, name=secondary.name, email=secondary.email, title=secondary.title, persona=secondary.persona),
        created_at=schemas.to_iso(api.created_at), created_by_aid=api.created_by_aid,
        updated_at=schemas.to_iso(api.updated_at), updated_by_aid=api.updated_by_aid,
        deprecated_at=schemas.to_iso(api.deprecated_at), deprecation_note=api.deprecation_note,
        watcher_count=watcher_count, my_role=role,
        capabilities=_capabilities(api, employee, db),
    )


@router.get("/apis/{api_id}", response_model=schemas.ApiDetail)
def get_api(api_id: str, db: Session = Depends(get_db), employee: models.Employee = Depends(current_employee)):
    api = get_active_api(api_id, db)  # raises 410 tombstone or 404 internally
    return _api_detail(api, employee, db)


@router.post("/documents/validate")
def validate_doc(document: schemas.ApiDocument):
    issues = spec_utils.validate_document(document)
    return {"issues": [i.model_dump() for i in issues]}


@router.post("/apis", response_model=schemas.ApiDetail, status_code=201)
def create_api(payload: schemas.CreateApiRequest, employee: models.Employee = Depends(current_employee), db: Session = Depends(get_db)):
    project = db.get(models.Project, payload.project_id)
    if not project:
        error(404, "NOT_FOUND", "Project not found")

    issues = spec_utils.validate_document(payload.document)
    if issues:
        error(422, "VALIDATION", "Validation failed", {"issues": [i.model_dump() for i in issues]})

    if payload.secondary_owner_aid == payload.primary_owner_aid:
        error(422, "VALIDATION", "Secondary owner must differ from primary", {"issues": [{"path": "secondary_owner_aid", "message": "Must differ from primary owner"}]})
    if not db.get(models.Employee, payload.secondary_owner_aid):
        error(422, "VALIDATION", "Unknown secondary owner", {"issues": [{"path": "secondary_owner_aid", "message": "Employee not found"}]})

    if employee.aid not in (payload.primary_owner_aid, payload.secondary_owner_aid):
        error(422, "VALIDATION", "You must be the primary or secondary owner to create this API", {"issues": [{"path": "primary_owner_aid", "message": "Current AID must be an owner"}]})

    slug = spec_utils.slugify(payload.document.name)
    existing = db.query(models.Api).filter(
        models.Api.project_id == payload.project_id, models.Api.slug == slug, models.Api.status != "DELETED"
    ).first()
    if existing:
        error(409, "CONFLICT", f"An API named '{payload.document.name}' already exists in this project")

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    api = models.Api(
        project_id=payload.project_id, name=payload.document.name, slug=slug,
        description=payload.document.description, base_url=payload.document.base_url,
        version=payload.document.version, status="ACTIVE",
        spec={"auth": payload.document.auth.model_dump(), "endpoints": [e.model_dump() for e in payload.document.endpoints]},
        primary_owner_aid=payload.primary_owner_aid, secondary_owner_aid=payload.secondary_owner_aid,
        revision=1, created_at=now, created_by_aid=employee.aid, updated_at=now, updated_by_aid=employee.aid,
    )
    with db.begin():
        db.add(api)
        db.flush()
        db.add(models.ChangelogEntry(
            api_id=api.id, revision=1, event_type="CREATED",
            version_from=None, version_to=api.version,
            diff_summary="", diff_items=[], change_note="API Created",
            alert_sent=False, recipient_count=0,
            snapshot={"name": api.name, "description": api.description, "base_url": api.base_url,
                      "version": api.version, "auth": api.spec["auth"], "endpoints": api.spec["endpoints"]},
            actor_aid=employee.aid, created_at=now,
        ))
        db.add(models.Watch(api_id=api.id, aid=employee.aid, created_at=now))

    db.refresh(api)
    return _api_detail(api, employee, db)


@router.delete("/apis/{api_id}", response_model=schemas.DeleteApiResult)
def delete_api(api_id: str, payload: schemas.DeleteApiRequest, employee: models.Employee = Depends(current_employee), db: Session = Depends(get_db)):
    from ..deps import require_owner
    from ..services import alert_engine
    from datetime import datetime, timezone

    api = get_active_api(api_id, db)
    require_owner(api, employee, db)

    if payload.confirm_name.strip() != api.name:
        error(422, "VALIDATION", "Name confirmation does not match", {"issues": [{"path": "confirm_name", "message": "Must exactly match the API name"}]})

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    endpoint_count = len(api.spec.get("endpoints", []))

    with db.begin():
        watchers = [w.aid for w in db.query(models.Watch).filter(models.Watch.api_id == api.id).all()]

        changelog = models.ChangelogEntry(
            api_id=api.id, revision=api.revision, event_type="DELETED",
            version_from=api.version, version_to=api.version,
            detected_severity="CRITICAL", severity="CRITICAL",
            diff_summary=f"API deleted: {endpoint_count} endpoints removed",
            diff_items=[], change_note=payload.deletion_reason,
            alert_sent=True, recipient_count=0,
            snapshot=None, actor_aid=employee.aid, created_at=now,
        )
        db.add(changelog)
        db.flush()

        event = alert_engine.AlertEvent(
            event_type="DELETED", severity="CRITICAL", actor_aid=employee.aid,
            note=payload.deletion_reason, diff_summary=changelog.diff_summary,
            version_from=api.version, version_to=api.version, changelog_id=changelog.id,
        )
        result = alert_engine.dispatch(db, api, event)
        changelog.recipient_count = len(result.recipients)

        api.status = "DELETED"
        api.deleted_at = now
        api.deleted_by_aid = employee.aid
        api.deletion_reason = payload.deletion_reason

    return schemas.DeleteApiResult(
        api_id=api.id, changelog_id=changelog.id,
        notified_count=len(result.recipients), notified_aids=result.recipients,
    )
