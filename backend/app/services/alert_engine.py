from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from .. import models


@dataclass
class AlertEvent:
    event_type: str
    severity: str
    actor_aid: str
    note: str
    diff_summary: str = ""
    version_from: Optional[str] = None
    version_to: Optional[str] = None
    changelog_id: Optional[str] = None
    affected_aids: list = field(default_factory=list)


@dataclass
class AlertResult:
    recipients: list
    notification_ids: list


def resolve_recipients(db: Session, api: models.Api, event: AlertEvent) -> list:
    seen: set = set()
    result: list = []

    def add(aid: str) -> None:
        if aid and aid != event.actor_aid and aid not in seen:
            seen.add(aid)
            result.append(aid)

    watchers = [w.aid for w in api.watches]
    primary = api.primary_owner_aid
    secondary = api.secondary_owner_aid
    etype = event.event_type
    sev = event.severity

    if etype == "UPDATED":
        if sev == "CRITICAL":
            for w in watchers:
                add(w)
            add(primary)
            add(secondary)
        elif sev in ("STANDARD", "SILENT"):
            for w in watchers:
                add(w)

    elif etype == "DELETED":
        for w in watchers:
            add(w)
        add(primary)
        add(secondary)

    elif etype in ("DEPRECATED", "OWNERS_REASSIGNED"):
        for w in watchers:
            add(w)
        add(primary)
        add(secondary)
        for aid in event.affected_aids:
            add(aid)

    elif etype in ("ACCESS_GRANTED", "ACCESS_REVOKED"):
        for aid in event.affected_aids:
            add(aid)
        add(primary)
        add(secondary)

    return result


def dispatch(db: Session, api: models.Api, event: AlertEvent) -> AlertResult:
    # Build denormalized api_path
    proj = api.project
    team = proj.team
    org = team.org
    api_path = f"{org.name} › {team.name} › {proj.name} › {api.name}"

    recipients = resolve_recipients(db, api, event)
    high_priority = event.severity == "CRITICAL"
    notification_ids: list = []
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    for aid in recipients:
        emp = db.get(models.Employee, aid)
        if emp is None:
            continue
        notif = models.Notification(
            recipient_aid=aid,
            api_id=api.id if api.status != "DELETED" else None,
            changelog_id=event.changelog_id,
            api_name=api.name,
            api_path=api_path,
            event_type=event.event_type,
            severity=event.severity,
            high_priority=high_priority,
            version_from=event.version_from,
            version_to=event.version_to,
            actor_aid=event.actor_aid,
            note=event.note,
            diff_summary=event.diff_summary,
            is_read=False,
            created_at=now,
        )
        db.add(notif)
        db.flush()
        notification_ids.append(notif.id)

    return AlertResult(recipients=recipients, notification_ids=notification_ids)
