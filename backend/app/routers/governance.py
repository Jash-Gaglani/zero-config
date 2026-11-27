"""
governance.py — Developer B
RBAC, watch, changelog, notifications, two-step update, owner reassignment, deprecation.
Adapted to use Developer A's error pattern (deps.error()) and deps helpers.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import get_db
from ..deps import current_employee, get_active_api, role_for, require_writer, require_owner, error
from ..services import alert_engine, changelog
from ..services.catalog_utils import build_api_detail, _emp_out
from ..services.governance_utils import parse_aids
from ..services.diff_engine import diff_documents

router = APIRouter(prefix="/api", tags=["governance"])

AID_RE = re.compile(r"^a\d{7}$")


# ---------------------------------------------------------------------------
# Permissions
# ---------------------------------------------------------------------------

@router.get("/apis/{api_id}/permissions", response_model=schemas.PermissionsView)
def get_permissions(
    api_id: str,
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    api = get_active_api(api_id, db)
    can_manage = role_for(api, employee.aid, db) == "OWNER"

    primary = db.get(models.Employee, api.primary_owner_aid)
    secondary = db.get(models.Employee, api.secondary_owner_aid)
    owners = [_emp_out(e) for e in [primary, secondary] if e]

    writers = []
    for grant in sorted(api.write_grants, key=lambda g: g.granted_at, reverse=True):
        emp = db.get(models.Employee, grant.aid)
        if emp:
            writers.append(schemas.WriterOut(
                employee=_emp_out(emp),
                granted_by_aid=grant.granted_by_aid,
                granted_at=schemas.to_iso(grant.granted_at),
            ))

    audit_rows = (
        db.query(models.RbacAudit)
        .filter(models.RbacAudit.api_id == api_id)
        .order_by(models.RbacAudit.created_at.desc())
        .limit(50).all()
    )
    audit = []
    for row in audit_rows:
        actor = db.get(models.Employee, row.actor_aid)
        audit.append(schemas.RbacAuditOut(
            id=row.id, actor_aid=row.actor_aid,
            actor_name=actor.name if actor else row.actor_aid,
            action=row.action, target_aids=row.target_aids or {},
            detail=row.detail or {}, created_at=schemas.to_iso(row.created_at),
        ))

    return schemas.PermissionsView(owners=owners, writers=writers, audit=audit, can_manage=can_manage)


@router.post("/apis/{api_id}/permissions/grant", response_model=schemas.GrantResult)
def grant_permissions(
    api_id: str,
    body: dict,
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    api = get_active_api(api_id, db)
    require_owner(api, employee, db)

    aids_raw: str = body.get("aids_raw", "")
    raw_tokens = re.split(r"[,;\s]+", aids_raw.strip())
    raw_tokens = [t.strip().lower() for t in raw_tokens if t.strip()]
    # Deduplicate preserving order
    seen: set = set()
    deduped: list = []
    for t in raw_tokens:
        if t not in seen:
            seen.add(t)
            deduped.append(t)

    granted, already_writers, skipped_owners, unknown, invalid_format = [], [], [], [], []

    if len([t for t in deduped if AID_RE.match(t)]) > 200:
        error(422, "VALIDATION", "Too many AIDs (max 200)", {"issues": [{"path": "aids_raw", "message": "Max 200 AIDs per request"}]})

    for token in deduped:
        if not AID_RE.match(token):
            invalid_format.append(token)
            continue
        if token in (api.primary_owner_aid, api.secondary_owner_aid):
            skipped_owners.append(token)
            continue
        emp = db.get(models.Employee, token)
        if emp is None:
            unknown.append(token)
            continue
        existing = db.get(models.WriteGrant, {"api_id": api.id, "aid": token})
        if existing:
            already_writers.append(token)
        else:
            granted.append(token)

    audit_id = None
    if granted:
        for aid in granted:
            db.add(models.WriteGrant(api_id=api.id, aid=aid, granted_by_aid=employee.aid))
        audit = models.RbacAudit(
            api_id=api.id, actor_aid=employee.aid, action="GRANT",
            target_aids=granted,
            detail={"unknown": unknown, "skipped_owners": skipped_owners},
        )
        db.add(audit)
        db.flush()
        audit_id = audit.id
        event = alert_engine.AlertEvent(
            event_type="ACCESS_GRANTED", severity="GOVERNANCE",
            actor_aid=employee.aid,
            note=f"Write access granted to {len(granted)} employee(s)",
            affected_aids=granted,
        )
        alert_engine.dispatch(db, api, event)
        db.commit()
    else:
        db.rollback()

    return schemas.GrantResult(
        granted=granted, already_writers=already_writers,
        skipped_owners=skipped_owners, unknown=unknown,
        invalid_format=invalid_format, audit_id=audit_id,
    )


@router.post("/apis/{api_id}/permissions/revoke", response_model=schemas.RevokeResult)
def revoke_permissions(
    api_id: str,
    body: dict,
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    api = get_active_api(api_id, db)
    require_owner(api, employee, db)
    aids: list = body.get("aids", [])

    revoked, not_writers = [], []
    for aid in aids:
        grant = db.get(models.WriteGrant, {"api_id": api.id, "aid": aid})
        if grant:
            db.delete(grant)
            revoked.append(aid)
        else:
            not_writers.append(aid)

    audit_id = None
    if revoked:
        audit = models.RbacAudit(
            api_id=api.id, actor_aid=employee.aid, action="REVOKE",
            target_aids=revoked, detail={},
        )
        db.add(audit)
        db.flush()
        audit_id = audit.id
        event = alert_engine.AlertEvent(
            event_type="ACCESS_REVOKED", severity="GOVERNANCE",
            actor_aid=employee.aid,
            note=f"Write access revoked from {len(revoked)} employee(s)",
            affected_aids=revoked,
        )
        alert_engine.dispatch(db, api, event)
        db.commit()
    else:
        db.rollback()

    return schemas.RevokeResult(revoked=revoked, not_writers=not_writers, audit_id=audit_id)


# ---------------------------------------------------------------------------
# Watch
# ---------------------------------------------------------------------------

@router.put("/apis/{api_id}/watch", response_model=schemas.WatchResponse)
def watch_api(
    api_id: str,
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    api = get_active_api(api_id, db)
    if not db.get(models.Watch, {"api_id": api.id, "aid": employee.aid}):
        db.add(models.Watch(api_id=api.id, aid=employee.aid))
        db.commit()
    watcher_count = db.query(models.Watch).filter(models.Watch.api_id == api.id).count()
    return schemas.WatchResponse(is_watching=True, watcher_count=watcher_count)


@router.delete("/apis/{api_id}/watch", response_model=schemas.WatchResponse)
def unwatch_api(
    api_id: str,
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    api = get_active_api(api_id, db)
    existing = db.get(models.Watch, {"api_id": api.id, "aid": employee.aid})
    if existing:
        db.delete(existing)
        db.commit()
    watcher_count = db.query(models.Watch).filter(models.Watch.api_id == api.id).count()
    return schemas.WatchResponse(is_watching=False, watcher_count=watcher_count)


@router.get("/me/watchlist")
def get_watchlist(
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    from ..routers.catalog import _api_summary
    watches = db.query(models.Watch).filter(models.Watch.aid == employee.aid).all()
    result = []
    for w in watches:
        api = db.get(models.Api, w.api_id)
        if api and api.status != "DELETED":
            result.append(_api_summary(api, db))
    return result


# ---------------------------------------------------------------------------
# Changelog
# ---------------------------------------------------------------------------

@router.get("/apis/{api_id}/changelog", response_model=list[schemas.ChangelogEntryOut])
def get_changelog(
    api_id: str,
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    # Works for deleted APIs too — check manually without 410
    api = db.get(models.Api, api_id)
    if api is None:
        error(404, "NOT_FOUND", "API not found")
    entries = (
        db.query(models.ChangelogEntry)
        .filter(models.ChangelogEntry.api_id == api_id)
        .order_by(models.ChangelogEntry.created_at.desc())
        .all()
    )
    return [changelog.to_out(e, db) for e in entries]


# ---------------------------------------------------------------------------
# Notifications
# ---------------------------------------------------------------------------

@router.get("/notifications", response_model=schemas.NotificationsResponse)
def get_notifications(
    unread_only: bool = False,
    limit: int = Query(default=50, le=200),
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    q = (
        db.query(models.Notification)
        .filter(models.Notification.recipient_aid == employee.aid)
        .order_by(models.Notification.created_at.desc())
    )
    if unread_only:
        q = q.filter(models.Notification.is_read == False)
    items = q.limit(limit).all()

    unread_count = (
        db.query(models.Notification)
        .filter(
            models.Notification.recipient_aid == employee.aid,
            models.Notification.is_read == False,
        )
        .count()
    )

    out = []
    for n in items:
        api = db.get(models.Api, n.api_id) if n.api_id else None
        api_deleted = (api is None or api.status == "DELETED") if n.api_id else True
        out.append(schemas.NotificationOut(
            id=n.id, api_id=n.api_id, api_name=n.api_name, api_path=n.api_path,
            api_deleted=api_deleted, event_type=n.event_type, severity=n.severity,
            high_priority=n.high_priority, version_from=n.version_from, version_to=n.version_to,
            actor_aid=n.actor_aid, note=n.note, diff_summary=n.diff_summary,
            changelog_id=n.changelog_id, is_read=n.is_read,
            created_at=schemas.to_iso(n.created_at),
        ))

    return schemas.NotificationsResponse(unread_count=unread_count, items=out)


@router.post("/notifications/{notification_id}/read", status_code=204)
def mark_read(
    notification_id: str,
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    n = db.get(models.Notification, notification_id)
    if n is None:
        error(404, "NOT_FOUND", "Notification not found")
    if n.recipient_aid != employee.aid:
        error(403, "FORBIDDEN", "You can only mark your own notifications as read")
    n.is_read = True
    db.commit()


@router.post("/notifications/read-all", status_code=204)
def mark_all_read(
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    db.query(models.Notification).filter(
        models.Notification.recipient_aid == employee.aid,
        models.Notification.is_read == False,
    ).update({"is_read": True})
    db.commit()


# ---------------------------------------------------------------------------
# Update: Preview (Step 1) + Commit (Step 2)
# ---------------------------------------------------------------------------

@router.post("/apis/{api_id}/update/preview")
def update_preview(
    api_id: str,
    body: schemas.UpdatePreviewRequest,
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    api = get_active_api(api_id, db)
    require_writer(api, employee, db)

    if body.base_revision != api.revision:
        error(409, "STALE_REVISION", "Someone else published changes.", {"current_revision": api.revision})

    from ..services.spec_utils import api_document_from_row
    old_doc = api_document_from_row(api)
    verdict = diff_documents(old_doc, body.document)

    watcher_count = db.query(models.Watch).filter(models.Watch.api_id == api.id).count()
    recipients = alert_engine.resolve_recipients(
        db, api,
        alert_engine.AlertEvent(
            event_type="UPDATED", severity=verdict.detected_severity,
            actor_aid=employee.aid, note="",
        ),
    )
    verdict.watcher_count = watcher_count
    verdict.recipients_preview = recipients
    verdict.base_revision = body.base_revision
    return verdict.model_dump()


@router.post("/apis/{api_id}/update/commit", response_model=schemas.UpdateCommitResult)
def update_commit(
    api_id: str,
    body: schemas.UpdateCommitRequest,
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    api = get_active_api(api_id, db)
    require_writer(api, employee, db)

    if body.base_revision != api.revision:
        error(409, "STALE_REVISION", "Someone else published changes.", {"current_revision": api.revision})

    from ..services.spec_utils import validate_document, slugify, parse_version, api_document_from_row
    issues = validate_document(body.document)
    if issues:
        error(422, "VALIDATION", "Document validation failed.", {"issues": [i.model_dump() for i in issues]})

    new_slug = slugify(body.document.name)
    if body.document.name != api.name:
        conflict = (
            db.query(models.Api)
            .filter(
                models.Api.project_id == api.project_id,
                models.Api.slug == new_slug,
                models.Api.status != "DELETED",
                models.Api.id != api.id,
            ).first()
        )
        if conflict:
            error(409, "CONFLICT", f"An API named '{body.document.name}' already exists in this project.")

    old_doc = api_document_from_row(api)
    verdict = diff_documents(old_doc, body.document)

    if not verdict.has_changes:
        error(422, "NO_CHANGES", "No changes detected between the current and submitted document.")

    v = body.verification
    # Guardrail: detected CRITICAL + notify OFF + blank/short suppression
    if verdict.detected_severity == "CRITICAL" and not v.notify_watchers:
        reason = (v.suppression_reason or "").strip()
        if len(reason) < 10:
            error(422, "VALIDATION", "Suppression reason required for suppressed Critical alert.",
                  {"issues": [{"path": "verification.suppression_reason",
                               "message": "Required (10+ chars) when suppressing a Critical alert."}]})

    if v.severity_override == "GOVERNANCE":
        error(422, "VALIDATION", "GOVERNANCE is not a valid override.",
              {"issues": [{"path": "verification.severity_override", "message": "Invalid value."}]})

    final_severity = v.severity_override or verdict.detected_severity

    try:
        old_v = parse_version(api.version)
        new_v = parse_version(body.document.version)
    except ValueError as e:
        error(422, "VALIDATION", str(e), {"issues": [{"path": "document.version", "message": str(e)}]})

    if new_v < old_v:
        error(422, "VALIDATION", "Version must not decrease.",
              {"issues": [{"path": "document.version", "message": "Version must not decrease."}]})

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    version_from = api.version

    with db.begin():
        api.spec = {"auth": body.document.auth.model_dump(), "endpoints": [e.model_dump() for e in body.document.endpoints]}
        api.name = body.document.name
        api.slug = new_slug
        api.description = body.document.description
        api.base_url = body.document.base_url
        api.version = body.document.version
        api.revision += 1
        api.updated_at = now
        api.updated_by_aid = employee.aid

        entry = changelog.record(
            db, api=api, event_type="UPDATED", actor_aid=employee.aid,
            version_from=version_from, version_to=body.document.version,
            detected_severity=verdict.detected_severity, severity=final_severity,
            diff_summary=verdict.diff_summary,
            diff_items=[item.model_dump() for item in verdict.items],
            change_note=v.change_note, alert_sent=v.notify_watchers,
            recipient_count=0,
            suppression_reason=v.suppression_reason if not v.notify_watchers else None,
        )

        notified_count = 0
        if v.notify_watchers:
            event = alert_engine.AlertEvent(
                event_type="UPDATED", severity=final_severity,
                actor_aid=employee.aid, note=v.change_note,
                diff_summary=verdict.diff_summary,
                version_from=version_from, version_to=body.document.version,
                changelog_id=entry.id,
            )
            result = alert_engine.dispatch(db, api, event)
            notified_count = len(result.recipients)
            entry.recipient_count = notified_count

    db.refresh(api)
    db.refresh(entry)
    return schemas.UpdateCommitResult(
        api=build_api_detail(api, employee.aid, db),
        changelog_entry=changelog.to_out(entry, db),
        notified_count=notified_count,
    )


# ---------------------------------------------------------------------------
# Owner reassignment
# ---------------------------------------------------------------------------

@router.put("/apis/{api_id}/owners", response_model=schemas.ApiDetail)
def reassign_owners(
    api_id: str,
    body: schemas.OwnersUpdateRequest,
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    api = get_active_api(api_id, db)
    require_owner(api, employee, db)

    if body.primary_owner_aid == body.secondary_owner_aid:
        error(422, "VALIDATION", "Primary and secondary owner must differ.",
              {"issues": [{"path": "secondary_owner_aid", "message": "Must differ from primary owner."}]})
    if not db.get(models.Employee, body.primary_owner_aid):
        error(422, "VALIDATION", "Primary owner not found.",
              {"issues": [{"path": "primary_owner_aid", "message": "Employee not found."}]})
    if not db.get(models.Employee, body.secondary_owner_aid):
        error(422, "VALIDATION", "Secondary owner not found.",
              {"issues": [{"path": "secondary_owner_aid", "message": "Employee not found."}]})

    old_primary = api.primary_owner_aid
    old_secondary = api.secondary_owner_aid
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    with db.begin():
        api.primary_owner_aid = body.primary_owner_aid
        api.secondary_owner_aid = body.secondary_owner_aid
        api.updated_at = now
        api.updated_by_aid = employee.aid
        api.revision += 1

        entry = changelog.record(
            db, api=api, event_type="OWNERS_REASSIGNED", actor_aid=employee.aid,
            version_from=api.version, version_to=api.version,
            detected_severity=None, severity="GOVERNANCE",
            diff_summary=f"Owners changed: {old_primary},{old_secondary} -> {body.primary_owner_aid},{body.secondary_owner_aid}",
            diff_items=[], change_note=body.note or "Owner reassignment",
            alert_sent=True, recipient_count=0,
        )
        audit = models.RbacAudit(
            api_id=api.id, actor_aid=employee.aid, action="OWNERS_REASSIGNED",
            target_aids=[body.primary_owner_aid, body.secondary_owner_aid],
            detail={"old_primary": old_primary, "old_secondary": old_secondary,
                    "new_primary": body.primary_owner_aid, "new_secondary": body.secondary_owner_aid},
        )
        db.add(audit)
        db.flush()
        event = alert_engine.AlertEvent(
            event_type="OWNERS_REASSIGNED", severity="GOVERNANCE",
            actor_aid=employee.aid, note=body.note or "Owner reassignment",
            changelog_id=entry.id, affected_aids=[old_primary, old_secondary],
        )
        result = alert_engine.dispatch(db, api, event)
        entry.recipient_count = len(result.recipients)

    db.refresh(api)
    return build_api_detail(api, employee.aid, db)


# ---------------------------------------------------------------------------
# Deprecation
# ---------------------------------------------------------------------------

@router.post("/apis/{api_id}/deprecate", response_model=schemas.ApiDetail)
def deprecate_api(
    api_id: str,
    body: schemas.DeprecateRequest,
    employee: models.Employee = Depends(current_employee),
    db: Session = Depends(get_db),
):
    api = get_active_api(api_id, db)
    require_owner(api, employee, db)
    if api.status != "ACTIVE":
        error(409, "CONFLICT", "Only ACTIVE APIs can be deprecated.")

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    with db.begin():
        api.status = "DEPRECATED"
        api.deprecated_at = now
        api.deprecated_by_aid = employee.aid
        api.deprecation_note = body.note
        api.updated_at = now
        api.updated_by_aid = employee.aid
        api.revision += 1

        entry = changelog.record(
            db, api=api, event_type="DEPRECATED", actor_aid=employee.aid,
            version_from=api.version, version_to=api.version,
            detected_severity=None, severity="GOVERNANCE",
            diff_summary=f"API deprecated: {body.note}",
            diff_items=[], change_note=body.note, alert_sent=True, recipient_count=0,
        )
        event = alert_engine.AlertEvent(
            event_type="DEPRECATED", severity="GOVERNANCE",
            actor_aid=employee.aid, note=body.note, changelog_id=entry.id,
        )
        result = alert_engine.dispatch(db, api, event)
        entry.recipient_count = len(result.recipients)

    db.refresh(api)
    return build_api_detail(api, employee.aid, db)
