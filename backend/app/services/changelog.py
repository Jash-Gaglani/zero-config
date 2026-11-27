from __future__ import annotations

from sqlalchemy.orm import Session

from .. import models, schemas


def record(
    db: Session,
    *,
    api: models.Api,
    event_type: str,
    actor_aid: str,
    version_from,
    version_to,
    detected_severity,
    severity,
    diff_summary: str,
    diff_items: list,
    change_note: str,
    alert_sent: bool,
    recipient_count: int,
    suppression_reason=None,
    snapshot=None,
) -> models.ChangelogEntry:
    from .spec_utils import api_document_from_row
    snap = snapshot if snapshot is not None else api_document_from_row(api).model_dump()
    entry = models.ChangelogEntry(
        api_id=api.id,
        revision=api.revision,
        event_type=event_type,
        version_from=version_from,
        version_to=version_to,
        detected_severity=detected_severity,
        severity=severity,
        diff_summary=diff_summary,
        diff_items=diff_items,
        change_note=change_note,
        alert_sent=alert_sent,
        recipient_count=recipient_count,
        suppression_reason=suppression_reason,
        snapshot=snap,
        actor_aid=actor_aid,
    )
    db.add(entry)
    db.flush()
    return entry


def to_out(entry: models.ChangelogEntry, db: Session) -> schemas.ChangelogEntryOut:
    actor = db.get(models.Employee, entry.actor_aid)
    actor_name = actor.name if actor else entry.actor_aid
    detected = entry.detected_severity
    final = entry.severity
    overridden = (
        detected is not None
        and final is not None
        and detected != final
        and final not in ("GOVERNANCE",)
    )
    items = [schemas.DiffItem(**d) for d in (entry.diff_items or [])]
    return schemas.ChangelogEntryOut(
        id=entry.id,
        revision=entry.revision,
        event_type=entry.event_type,
        version_from=entry.version_from,
        version_to=entry.version_to,
        detected_severity=entry.detected_severity,
        severity=entry.severity,
        severity_overridden=overridden,
        diff_summary=entry.diff_summary,
        diff_items=items,
        change_note=entry.change_note,
        alert_sent=entry.alert_sent,
        recipient_count=entry.recipient_count,
        suppression_reason=entry.suppression_reason,
        actor_aid=entry.actor_aid,
        actor_name=actor_name,
        created_at=schemas.to_iso(entry.created_at),
    )
