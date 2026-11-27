import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column, String, Text, Boolean, Integer, DateTime, ForeignKey, JSON,
    UniqueConstraint, Index, CheckConstraint, text
)
from sqlalchemy.orm import relationship
from .db import Base

def new_id():
    return str(uuid.uuid4())

def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Org(Base):
    __tablename__ = "orgs"
    id = Column(String(36), primary_key=True, default=new_id)
    name = Column(Text, nullable=False)
    slug = Column(Text, nullable=False, unique=True)
    description = Column(Text, default="")
    teams = relationship("Team", back_populates="org")


class Team(Base):
    __tablename__ = "teams"
    id = Column(String(36), primary_key=True, default=new_id)
    org_id = Column(String(36), ForeignKey("orgs.id", ondelete="RESTRICT"), nullable=False)
    name = Column(Text, nullable=False)
    slug = Column(Text, nullable=False)
    description = Column(Text, default="")
    org = relationship("Org", back_populates="teams")
    projects = relationship("Project", back_populates="team")
    __table_args__ = (UniqueConstraint("org_id", "slug"),)


class Project(Base):
    __tablename__ = "projects"
    id = Column(String(36), primary_key=True, default=new_id)
    team_id = Column(String(36), ForeignKey("teams.id", ondelete="RESTRICT"), nullable=False)
    name = Column(Text, nullable=False)
    slug = Column(Text, nullable=False)
    description = Column(Text, default="")
    team = relationship("Team", back_populates="projects")
    apis = relationship("Api", back_populates="project")
    __table_args__ = (UniqueConstraint("team_id", "slug"),)


class Employee(Base):
    __tablename__ = "employees"
    aid = Column(String(8), primary_key=True)
    name = Column(Text, nullable=False)
    email = Column(Text, nullable=False)
    title = Column(Text, default="")
    persona = Column(String(20), nullable=True)  # READER | WRITER | OWNER | null


class Api(Base):
    __tablename__ = "apis"
    id = Column(String(36), primary_key=True, default=new_id)
    project_id = Column(String(36), ForeignKey("projects.id", ondelete="RESTRICT"), nullable=False)
    name = Column(Text, nullable=False)
    slug = Column(Text, nullable=False)
    description = Column(Text, default="")
    base_url = Column(Text, nullable=False)
    version = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False, default="ACTIVE")  # ACTIVE | DEPRECATED | DELETED
    spec = Column(JSON, nullable=False)  # {auth: {...}, endpoints: [...]}
    primary_owner_aid = Column(String(8), ForeignKey("employees.aid"), nullable=False)
    secondary_owner_aid = Column(String(8), ForeignKey("employees.aid"), nullable=False)
    revision = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, default=utcnow)
    created_by_aid = Column(String(8), nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)
    updated_by_aid = Column(String(8), nullable=False)
    deprecated_at = Column(DateTime, nullable=True)
    deprecated_by_aid = Column(String(8), nullable=True)
    deprecation_note = Column(Text, nullable=True)
    deleted_at = Column(DateTime, nullable=True)
    deleted_by_aid = Column(String(8), nullable=True)
    deletion_reason = Column(Text, nullable=True)

    project = relationship("Project", back_populates="apis")
    primary_owner = relationship("Employee", foreign_keys=[primary_owner_aid])
    secondary_owner = relationship("Employee", foreign_keys=[secondary_owner_aid])
    watches = relationship("Watch", back_populates="api", cascade="all, delete-orphan")
    write_grants = relationship("WriteGrant", back_populates="api", cascade="all, delete-orphan")
    changelog_entries = relationship("ChangelogEntry", back_populates="api", cascade="all, delete-orphan")
    rbac_audit = relationship("RbacAudit", back_populates="api", cascade="all, delete-orphan")

    __table_args__ = (
        Index(
            "uq_api_slug_active", "project_id", "slug",
            unique=True, sqlite_where=text("status <> 'DELETED'"),
        ),
    )


class WriteGrant(Base):
    __tablename__ = "write_grants"
    api_id = Column(String(36), ForeignKey("apis.id"), primary_key=True)
    aid = Column(String(8), ForeignKey("employees.aid"), primary_key=True)
    granted_by_aid = Column(String(8), ForeignKey("employees.aid"), nullable=False)
    granted_at = Column(DateTime, default=utcnow)
    api = relationship("Api", back_populates="write_grants")
    employee = relationship("Employee", foreign_keys=[aid])
    granted_by = relationship("Employee", foreign_keys=[granted_by_aid])


class Watch(Base):
    __tablename__ = "watches"
    api_id = Column(String(36), ForeignKey("apis.id"), primary_key=True)
    aid = Column(String(8), ForeignKey("employees.aid"), primary_key=True)
    created_at = Column(DateTime, default=utcnow)
    api = relationship("Api", back_populates="watches")


class ChangelogEntry(Base):
    __tablename__ = "changelog_entries"
    id = Column(String(36), primary_key=True, default=new_id)
    api_id = Column(String(36), ForeignKey("apis.id", ondelete="CASCADE"), nullable=False)
    revision = Column(Integer, nullable=False)
    event_type = Column(String(30), nullable=False)
    version_from = Column(String(20), nullable=True)
    version_to = Column(String(20), nullable=True)
    detected_severity = Column(String(20), nullable=True)
    severity = Column(String(20), nullable=True)
    diff_summary = Column(Text, default="")
    diff_items = Column(JSON, default=list)
    change_note = Column(Text, default="")
    alert_sent = Column(Boolean, default=False)
    recipient_count = Column(Integer, default=0)
    suppression_reason = Column(Text, nullable=True)
    snapshot = Column(JSON, nullable=True)
    actor_aid = Column(String(8), ForeignKey("employees.aid"), nullable=False)
    created_at = Column(DateTime, default=utcnow)
    api = relationship("Api", back_populates="changelog_entries")
    actor = relationship("Employee", foreign_keys=[actor_aid])
    notifications = relationship("Notification", back_populates="changelog_entry")


class RbacAudit(Base):
    __tablename__ = "rbac_audit"
    id = Column(String(36), primary_key=True, default=new_id)
    api_id = Column(String(36), ForeignKey("apis.id", ondelete="CASCADE"), nullable=False)
    actor_aid = Column(String(8), nullable=False)
    action = Column(String(30), nullable=False)  # GRANT | REVOKE | OWNERS_REASSIGNED
    target_aids = Column(JSON, default=list)
    detail = Column(JSON, default=dict)
    created_at = Column(DateTime, default=utcnow)
    api = relationship("Api", back_populates="rbac_audit")


class Notification(Base):
    __tablename__ = "notifications"
    id = Column(String(36), primary_key=True, default=new_id)
    recipient_aid = Column(String(8), ForeignKey("employees.aid"), nullable=False)
    api_id = Column(String(36), ForeignKey("apis.id", ondelete="SET NULL"), nullable=True)
    changelog_id = Column(String(36), ForeignKey("changelog_entries.id", ondelete="SET NULL"), nullable=True)
    api_name = Column(Text, nullable=False)
    api_path = Column(Text, nullable=False)
    event_type = Column(String(30), nullable=False)
    severity = Column(String(20), nullable=False)
    high_priority = Column(Boolean, default=False)
    version_from = Column(String(20), nullable=True)
    version_to = Column(String(20), nullable=True)
    actor_aid = Column(String(8), nullable=False)
    note = Column(Text, default="")
    diff_summary = Column(Text, default="")
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=utcnow)
    recipient = relationship("Employee", foreign_keys=[recipient_aid])
    api = relationship("Api", foreign_keys=[api_id])
    changelog_entry = relationship("ChangelogEntry", back_populates="notifications")

    __table_args__ = (
        Index("ix_notif_recipient_read_created", "recipient_aid", "is_read", "created_at"),
    )
