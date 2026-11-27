"""
Tests for services/alert_engine.py — one test per row of the recipient table.
Actor is always excluded; recipients are de-duplicated.
"""
import pytest
from unittest.mock import MagicMock

from app.services.alert_engine import AlertEvent, AlertResult, resolve_recipients


def _make_api(
    primary: str = "a1000003",
    secondary: str = "a1000004",
    watchers: list[str] | None = None,
    status: str = "ACTIVE",
):
    api = MagicMock()
    api.id = "api-lot-yield"
    api.name = "Lot Yield Status API"
    api.status = status
    api.primary_owner_aid = primary
    api.secondary_owner_aid = secondary
    # watches
    watches = []
    for aid in (watchers or []):
        w = MagicMock()
        w.aid = aid
        watches.append(w)
    api.watches = watches
    # For api_path construction
    proj = MagicMock()
    proj.name = "Lot Tracking"
    team = MagicMock()
    team.name = "Fab Operations"
    org = MagicMock()
    org.name = "Manufacturing Technology"
    team.org = org
    proj.team = team
    api.project = proj
    return api


def _db():
    db = MagicMock()
    # db.get returns None by default (employees not needed for resolve_recipients)
    db.get.return_value = None
    return db


# ---------------------------------------------------------------------------
# UPDATED CRITICAL
# ---------------------------------------------------------------------------

def test_updated_critical_includes_watchers_and_owners():
    api = _make_api(watchers=["a1000001", "a1000007"])
    event = AlertEvent(event_type="UPDATED", severity="CRITICAL", actor_aid="a1000002", note="")
    result = resolve_recipients(_db(), api, event)
    assert "a1000001" in result
    assert "a1000007" in result
    assert "a1000003" in result  # primary
    assert "a1000004" in result  # secondary
    assert "a1000002" not in result  # actor excluded


def test_updated_critical_actor_is_primary_excluded():
    api = _make_api(primary="a1000003", watchers=["a1000001"])
    event = AlertEvent(event_type="UPDATED", severity="CRITICAL", actor_aid="a1000003", note="")
    result = resolve_recipients(_db(), api, event)
    assert "a1000003" not in result
    assert "a1000001" in result
    assert "a1000004" in result


# ---------------------------------------------------------------------------
# UPDATED STANDARD
# ---------------------------------------------------------------------------

def test_updated_standard_watchers_only():
    api = _make_api(watchers=["a1000001", "a1000007"])
    event = AlertEvent(event_type="UPDATED", severity="STANDARD", actor_aid="a1000002", note="")
    result = resolve_recipients(_db(), api, event)
    assert "a1000001" in result
    assert "a1000007" in result
    assert "a1000003" not in result  # owners NOT included for STANDARD
    assert "a1000004" not in result


# ---------------------------------------------------------------------------
# UPDATED SILENT
# ---------------------------------------------------------------------------

def test_updated_silent_watchers_only():
    api = _make_api(watchers=["a1000001"])
    event = AlertEvent(event_type="UPDATED", severity="SILENT", actor_aid="a1000002", note="")
    result = resolve_recipients(_db(), api, event)
    assert "a1000001" in result
    assert "a1000003" not in result
    assert "a1000004" not in result


# ---------------------------------------------------------------------------
# DELETED (always CRITICAL)
# ---------------------------------------------------------------------------

def test_deleted_includes_watchers_and_owners():
    api = _make_api(watchers=["a1000001", "a1000010"], status="ACTIVE")
    event = AlertEvent(event_type="DELETED", severity="CRITICAL", actor_aid="a1000003", note="Reason")
    result = resolve_recipients(_db(), api, event)
    assert "a1000001" in result
    assert "a1000010" in result
    assert "a1000004" in result  # co-owner
    assert "a1000003" not in result  # actor (deleter) excluded


# ---------------------------------------------------------------------------
# DEPRECATED
# ---------------------------------------------------------------------------

def test_deprecated_includes_watchers_and_owners():
    api = _make_api(watchers=["a1000001"])
    event = AlertEvent(event_type="DEPRECATED", severity="GOVERNANCE", actor_aid="a1000003", note="")
    result = resolve_recipients(_db(), api, event)
    assert "a1000001" in result
    assert "a1000004" in result
    assert "a1000003" not in result  # actor excluded


# ---------------------------------------------------------------------------
# OWNERS_REASSIGNED
# ---------------------------------------------------------------------------

def test_owners_reassigned_includes_old_owners():
    api = _make_api(primary="a1000005", secondary="a1000009", watchers=["a1000001"])
    event = AlertEvent(
        event_type="OWNERS_REASSIGNED",
        severity="GOVERNANCE",
        actor_aid="a1000005",
        note="",
        affected_aids=["a1000003", "a1000004"],  # old owners
    )
    result = resolve_recipients(_db(), api, event)
    assert "a1000003" in result  # old primary
    assert "a1000004" in result  # old secondary
    assert "a1000009" in result  # new co-owner
    assert "a1000001" in result  # watcher
    assert "a1000005" not in result  # actor excluded


# ---------------------------------------------------------------------------
# ACCESS_GRANTED
# ---------------------------------------------------------------------------

def test_access_granted_notifies_affected_and_owners():
    api = _make_api(watchers=[])
    event = AlertEvent(
        event_type="ACCESS_GRANTED",
        severity="GOVERNANCE",
        actor_aid="a1000003",
        note="",
        affected_aids=["a1000006", "a1000007", "a1000008"],
    )
    result = resolve_recipients(_db(), api, event)
    assert "a1000006" in result
    assert "a1000007" in result
    assert "a1000008" in result
    assert "a1000004" in result  # secondary owner
    assert "a1000003" not in result  # actor (grantor) excluded


# ---------------------------------------------------------------------------
# ACCESS_REVOKED
# ---------------------------------------------------------------------------

def test_access_revoked_notifies_affected_and_owners():
    api = _make_api(watchers=[])
    event = AlertEvent(
        event_type="ACCESS_REVOKED",
        severity="GOVERNANCE",
        actor_aid="a1000003",
        note="",
        affected_aids=["a1000006"],
    )
    result = resolve_recipients(_db(), api, event)
    assert "a1000006" in result
    assert "a1000004" in result
    assert "a1000003" not in result


# ---------------------------------------------------------------------------
# Deduplication
# ---------------------------------------------------------------------------

def test_no_duplicates_when_watcher_is_owner():
    # a1000003 is both a watcher and the secondary owner
    api = _make_api(primary="a1000005", secondary="a1000003", watchers=["a1000003", "a1000001"])
    event = AlertEvent(event_type="UPDATED", severity="CRITICAL", actor_aid="a1000002", note="")
    result = resolve_recipients(_db(), api, event)
    assert result.count("a1000003") == 1


def test_no_duplicates_in_owners_reassigned_affected():
    api = _make_api(primary="a1000005", secondary="a1000009", watchers=[])
    event = AlertEvent(
        event_type="OWNERS_REASSIGNED",
        severity="GOVERNANCE",
        actor_aid="a1000005",
        note="",
        affected_aids=["a1000009", "a1000005"],  # current co-owner + actor (both should be handled)
    )
    result = resolve_recipients(_db(), api, event)
    assert result.count("a1000009") == 1
    assert "a1000005" not in result  # actor excluded
