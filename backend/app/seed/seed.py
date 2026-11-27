import json
import os
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from .. import models

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")


def _load(name):
    with open(os.path.join(DATA_DIR, name)) as f:
        return json.load(f)


def run_seed_if_empty(db: Session):
    if db.query(models.Org).count() > 0:
        return

    employees = _load("employees.json")
    hierarchy = _load("hierarchy.json")
    apis = _load("apis.json")

    for e in employees:
        db.add(models.Employee(**e))
    db.commit()

    for o in hierarchy["orgs"]:
        o = dict(o)
        o.setdefault("description", "")
        db.add(models.Org(**o))
    for t in hierarchy["teams"]:
        t = dict(t)
        t.setdefault("description", "")
        db.add(models.Team(**t))
    for p in hierarchy["projects"]:
        p = dict(p)
        p.setdefault("description", "")
        db.add(models.Project(**p))
    db.commit()

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    for a in apis:
        from ..services.spec_utils import slugify
        api = models.Api(
            id=a["id"],
            project_id=a["project_id"],
            name=a["name"],
            slug=slugify(a["name"]),
            description=a.get("description", ""),
            base_url=a["base_url"],
            version=a["version"],
            status=a.get("status", "ACTIVE"),
            spec={"auth": a["auth"], "endpoints": a["endpoints"]},
            primary_owner_aid=a["primary_owner_aid"],
            secondary_owner_aid=a["secondary_owner_aid"],
            revision=1,
            created_at=now,
            created_by_aid=a["primary_owner_aid"],
            updated_at=now,
            updated_by_aid=a["primary_owner_aid"],
        )
        db.add(api)
        db.flush()

        db.add(models.ChangelogEntry(
            api_id=api.id, revision=1, event_type="CREATED",
            version_from=None, version_to=api.version,
            detected_severity=None, severity=None,
            diff_summary="", diff_items=[], change_note="API Created",
            alert_sent=False, recipient_count=0,
            snapshot={"auth": a["auth"], "endpoints": a["endpoints"], "name": a["name"],
                      "description": a.get("description", ""), "base_url": a["base_url"], "version": a["version"]},
            actor_aid=a["primary_owner_aid"], created_at=now,
        ))

    db.commit()

    # Seed watches: Priya watches Lot Yield + Wafer Inspection; Aisha watches Lot Yield; Ravi watches Wafer Inspection
    watch_pairs = [
        ("api-lot-yield", "a1000001"),
        ("api-wafer-inspection", "a1000001"),
        ("api-lot-yield", "a1000007"),
        ("api-wafer-inspection", "a1000010"),
    ]
    for api_id, aid in watch_pairs:
        db.add(models.Watch(api_id=api_id, aid=aid, created_at=now))

    # Seed write grant: Marcus is a pre-granted writer on Lot Yield
    db.add(models.WriteGrant(api_id="api-lot-yield", aid="a1000002", granted_by_aid="a1000003", granted_at=now))

    db.commit()

    # Historical changelog + notifications for Lot Yield (2 extra entries: STANDARD v2.0->v2.1, SILENT)
    lot_yield = db.get(models.Api, "api-lot-yield")
    earlier = now - timedelta(days=5)
    db.add(models.ChangelogEntry(
        api_id=lot_yield.id, revision=1, event_type="UPDATED",
        version_from="v2.0", version_to="v2.1",
        detected_severity="STANDARD", severity="STANDARD",
        diff_summary="1 non-breaking change",
        diff_items=[{"severity": "STANDARD", "kind": "FIELD_ADDED_OPTIONAL", "location": "GET /lots/{lot_id}/yield › response[200].bins", "message": "Response field `bins` added"}],
        change_note="Add optional bin breakdown", alert_sent=True, recipient_count=1,
        snapshot=None, actor_aid="a1000003", created_at=earlier,
    ))
    even_earlier = now - timedelta(days=10)
    db.add(models.ChangelogEntry(
        api_id=lot_yield.id, revision=1, event_type="UPDATED",
        version_from="v2.0", version_to="v2.0",
        detected_severity="SILENT", severity="SILENT",
        diff_summary="1 editorial change",
        diff_items=[{"severity": "SILENT", "kind": "DESCRIPTION_CHANGED", "location": "description", "message": "Description updated"}],
        change_note="Clarify description", alert_sent=False, recipient_count=0,
        snapshot=None, actor_aid="a1000003", created_at=even_earlier,
    ))
    db.commit()

    # 2 already-read notifications for Priya
    db.add(models.Notification(
        recipient_aid="a1000001", api_id=lot_yield.id, changelog_id=None,
        api_name=lot_yield.name, api_path="Manufacturing Technology › Fab Operations › Lot Tracking › Lot Yield Status API",
        event_type="UPDATED", severity="STANDARD", high_priority=False,
        version_from="v2.0", version_to="v2.1", actor_aid="a1000003",
        note="Add optional bin breakdown", diff_summary="1 non-breaking change",
        is_read=True, created_at=earlier,
    ))
    wafer = db.get(models.Api, "api-wafer-inspection")
    db.add(models.Notification(
        recipient_aid="a1000001", api_id=wafer.id, changelog_id=None,
        api_name=wafer.name, api_path="Manufacturing Technology › Fab Operations › Equipment Monitoring › Wafer Inspection Report API",
        event_type="CREATED", severity="STANDARD", high_priority=False,
        version_from=None, version_to=wafer.version, actor_aid="a1000003",
        note="API Created", diff_summary="",
        is_read=True, created_at=even_earlier,
    ))
    db.commit()

    # 2 historical RBAC audit entries
    db.add(models.RbacAudit(
        api_id=lot_yield.id, actor_aid="a1000003", action="GRANT",
        target_aids=["a1000002"], detail={}, created_at=earlier,
    ))
    db.add(models.RbacAudit(
        api_id=wafer.id, actor_aid="a1000003", action="GRANT",
        target_aids=["a1000004"], detail={"note": "co-owner setup"}, created_at=even_earlier,
    ))
    db.commit()
