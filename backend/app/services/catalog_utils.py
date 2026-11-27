"""
catalog_utils.py — shared helpers used by both A's catalog and B's governance router.
Thin wrappers around the functions already in routers/catalog.py and deps.py.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from .. import models, schemas
from ..deps import role_for, build_hierarchy_ref


def _emp_out(emp: models.Employee) -> schemas.EmployeeOut:
    return schemas.EmployeeOut(
        aid=emp.aid, name=emp.name, email=emp.email,
        title=emp.title, persona=emp.persona,
    )


def build_api_detail(api: models.Api, actor_aid: str, db: Session) -> schemas.ApiDetail:
    from .spec_utils import api_document_from_row
    doc = api_document_from_row(api)
    hierarchy = build_hierarchy_ref(api, db)
    primary = db.get(models.Employee, api.primary_owner_aid)
    secondary = db.get(models.Employee, api.secondary_owner_aid)
    watcher_count = db.query(models.Watch).filter(models.Watch.api_id == api.id).count()
    role = role_for(api, actor_aid, db)
    not_deleted = api.status != "DELETED"
    caps = schemas.Capabilities(
        can_edit=role in ("WRITER", "OWNER") and not_deleted,
        can_manage_access=role == "OWNER",
        can_reassign_owners=role == "OWNER",
        can_deprecate=role == "OWNER" and api.status == "ACTIVE",
        can_delete=role == "OWNER",
        is_watching=db.get(models.Watch, {"api_id": api.id, "aid": actor_aid}) is not None,
    )
    return schemas.ApiDetail(
        id=api.id, slug=api.slug, status=api.status, revision=api.revision,
        hierarchy=hierarchy, document=doc,
        primary_owner=_emp_out(primary),
        secondary_owner=_emp_out(secondary),
        created_at=schemas.to_iso(api.created_at),
        created_by_aid=api.created_by_aid,
        updated_at=schemas.to_iso(api.updated_at),
        updated_by_aid=api.updated_by_aid,
        deprecated_at=schemas.to_iso(api.deprecated_at),
        deprecation_note=api.deprecation_note,
        watcher_count=watcher_count,
        my_role=role,
        capabilities=caps,
    )
