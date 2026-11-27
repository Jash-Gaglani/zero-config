from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field

Role = Literal["READER", "WRITER", "OWNER"]
ApiStatus = Literal["ACTIVE", "DEPRECATED", "DELETED"]
Severity = Literal["CRITICAL", "STANDARD", "GOVERNANCE", "SILENT"]
HttpMethod = Literal["GET", "POST", "PUT", "PATCH", "DELETE"]
ContentType = Literal["application/json", "application/xml"]
FieldType = Literal["string", "integer", "number", "boolean", "date-time", "object", "array"]
AuthType = Literal["none", "api_key", "bearer", "basic"]
EventType = Literal["CREATED", "UPDATED", "DEPRECATED", "OWNERS_REASSIGNED", "DELETED",
                     "ACCESS_GRANTED", "ACCESS_REVOKED"]
PresetKind = Literal["HAPPY_PATH", "INVALID_PAYLOAD", "UNAUTHORIZED_BOUNDARY"]


class ValidationIssue(BaseModel):
    path: str
    message: str


class FieldDef(BaseModel):
    name: str
    type: FieldType
    required: bool = False
    description: str = ""
    example: Optional[str] = None
    enum: Optional[list[str]] = None
    children: list["FieldDef"] = Field(default_factory=list)
    items_type: Optional[FieldType] = None


class HeaderDef(BaseModel):
    name: str
    required: bool = False
    description: str = ""
    example: Optional[str] = None


class BodyDef(BaseModel):
    content_type: ContentType
    xml_root: Optional[str] = None
    fields: list[FieldDef] = Field(default_factory=list)
    sample: Optional[str] = None


class ResponseDef(BaseModel):
    status: int
    description: str = ""
    body: Optional[BodyDef] = None


class Endpoint(BaseModel):
    id: str
    method: HttpMethod
    path: str
    summary: str
    description: str = ""
    path_params: list[FieldDef] = Field(default_factory=list)
    query_params: list[FieldDef] = Field(default_factory=list)
    headers: list[HeaderDef] = Field(default_factory=list)
    request: Optional[BodyDef] = None
    responses: list[ResponseDef] = Field(default_factory=list)


class AuthSpec(BaseModel):
    type: AuthType
    header_name: Optional[str] = None
    description: str = ""
    example_value: Optional[str] = None


class ApiDocument(BaseModel):
    name: str
    description: str
    base_url: str
    version: str
    auth: AuthSpec
    endpoints: list[Endpoint]


class EmployeeOut(BaseModel):
    aid: str
    name: str
    email: str
    title: str
    persona: Optional[str] = None


class HierarchyRef(BaseModel):
    org_id: str
    org_name: str
    team_id: str
    team_name: str
    project_id: str
    project_name: str
    path_string: str


class Capabilities(BaseModel):
    can_edit: bool
    can_manage_access: bool
    can_reassign_owners: bool
    can_deprecate: bool
    can_delete: bool
    is_watching: bool


class ApiSummary(BaseModel):
    id: str
    name: str
    slug: str
    version: str
    status: ApiStatus
    project_id: str
    primary_owner_aid: str
    secondary_owner_aid: str
    updated_at: str
    updated_by_aid: str
    endpoint_count: int
    content_types: list[ContentType]


class ApiDetail(BaseModel):
    id: str
    slug: str
    status: ApiStatus
    revision: int
    hierarchy: HierarchyRef
    document: ApiDocument
    primary_owner: EmployeeOut
    secondary_owner: EmployeeOut
    created_at: str
    created_by_aid: str
    updated_at: str
    updated_by_aid: str
    deprecated_at: Optional[str] = None
    deprecation_note: Optional[str] = None
    watcher_count: int
    my_role: Role
    capabilities: Capabilities


class ApiTombstone(BaseModel):
    id: str
    name: str
    hierarchy: HierarchyRef
    deleted_at: str
    deleted_by_aid: str
    deletion_reason: str


class TreeApi(BaseModel):
    id: str
    name: str
    version: str
    status: ApiStatus

class TreeProject(BaseModel):
    id: str
    name: str
    apis: list[TreeApi]

class TreeTeam(BaseModel):
    id: str
    name: str
    projects: list[TreeProject]

class TreeOrg(BaseModel):
    id: str
    name: str
    teams: list[TreeTeam]


class CreateApiRequest(BaseModel):
    project_id: str
    document: ApiDocument
    primary_owner_aid: str
    secondary_owner_aid: str


class DeleteApiRequest(BaseModel):
    confirm_name: str
    deletion_reason: str = Field(min_length=10, max_length=500)


class DeleteApiResult(BaseModel):
    api_id: str
    changelog_id: str
    notified_count: int
    notified_aids: list[str]


# --- Governance shapes (owned by Developer B, included here so A's code can reference them) ---

class WriterOut(BaseModel):
    employee: EmployeeOut
    granted_by_aid: str
    granted_at: str

class RbacAuditOut(BaseModel):
    id: str
    action: str
    target_aids: list[str]
    detail: dict
    actor_aid: str
    actor_name: str
    created_at: str

class PermissionsView(BaseModel):
    owners: list[EmployeeOut]
    writers: list[WriterOut]
    audit: list[RbacAuditOut]
    can_manage: bool

class DiffItem(BaseModel):
    severity: Literal["CRITICAL", "STANDARD", "SILENT"]
    kind: str
    location: str
    message: str
    before: Optional[str] = None
    after: Optional[str] = None

class ChangelogEntryOut(BaseModel):
    id: str
    revision: int
    event_type: EventType
    version_from: Optional[str] = None
    version_to: Optional[str] = None
    detected_severity: Optional[Severity] = None
    severity: Optional[Severity] = None
    severity_overridden: bool = False
    diff_summary: str
    diff_items: list[DiffItem]
    change_note: str
    alert_sent: bool
    recipient_count: int
    suppression_reason: Optional[str] = None
    actor_aid: str
    actor_name: str
    created_at: str

class NotificationOut(BaseModel):
    id: str
    api_id: Optional[str]
    api_name: str
    api_path: str
    api_deleted: bool
    event_type: EventType
    severity: Severity
    high_priority: bool
    version_from: Optional[str] = None
    version_to: Optional[str] = None
    actor_aid: str
    note: str
    diff_summary: str
    changelog_id: Optional[str]
    is_read: bool
    created_at: str


def to_iso(dt) -> Optional[str]:
    if dt is None:
        return None
    return dt.isoformat(timespec="microseconds") + "Z"


# ---------------------------------------------------------------------------
# Governance schemas (Developer B)
# ---------------------------------------------------------------------------

class GrantResult(BaseModel):
    granted: list[str]
    already_writers: list[str]
    skipped_owners: list[str]
    unknown: list[str]
    invalid_format: list[str]
    audit_id: Optional[str] = None


class RevokeResult(BaseModel):
    revoked: list[str]
    not_writers: list[str]
    audit_id: Optional[str] = None


class WatchResponse(BaseModel):
    is_watching: bool
    watcher_count: int


class NotificationsResponse(BaseModel):
    unread_count: int
    items: list[NotificationOut]


class DiffVerdict(BaseModel):
    has_changes: bool
    detected_severity: Literal["CRITICAL", "STANDARD", "SILENT"]
    items: list[DiffItem]
    diff_summary: str
    default_notify: bool
    version_from: str
    version_to: str
    suggested_version: Optional[str] = None
    version_warning: Optional[str] = None
    watcher_count: int
    recipients_preview: list[str]
    base_revision: int


class Verification(BaseModel):
    notify_watchers: bool
    severity_override: Optional[Literal["CRITICAL", "STANDARD", "SILENT"]] = None
    change_note: str
    suppression_reason: Optional[str] = None


class UpdatePreviewRequest(BaseModel):
    base_revision: int
    document: ApiDocument


class UpdateCommitRequest(BaseModel):
    base_revision: int
    document: ApiDocument
    verification: Verification


class UpdateCommitResult(BaseModel):
    api: ApiDetail
    changelog_entry: ChangelogEntryOut
    notified_count: int


class OwnersUpdateRequest(BaseModel):
    primary_owner_aid: str
    secondary_owner_aid: str
    note: str = ""


class DeprecateRequest(BaseModel):
    note: str
