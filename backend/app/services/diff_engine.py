"""
diff_engine.py — Developer B
Implements diff_documents(old, new) -> DiffVerdict.
Every diff classification rule from contracts section 4 is implemented here.
"""
from __future__ import annotations

from app.schemas import (
    ApiDocument, BodyDef, DiffItem, DiffVerdict, Endpoint, FieldDef, HeaderDef,
)


# ---------------------------------------------------------------------------
# Severity ordering
# ---------------------------------------------------------------------------

_SEV_ORDER = {"CRITICAL": 3, "STANDARD": 2, "SILENT": 1}


def _max_sev(*sevs: str) -> str:
    return max(sevs, key=lambda s: _SEV_ORDER.get(s, 0))


# ---------------------------------------------------------------------------
# Version helpers
# ---------------------------------------------------------------------------

def _parse_version(v: str) -> tuple[int, int, int]:
    import re
    m = re.match(r"^v(\d+)\.(\d+)(?:\.(\d+))?$", v)
    if not m:
        return (0, 0, 0)
    return int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)


def _version_kind(old: str, new: str) -> str | None:
    ov = _parse_version(old)
    nv = _parse_version(new)
    if ov == nv:
        return None
    if nv[0] > ov[0]:
        return "VERSION_MAJOR"
    if nv[1] > ov[1]:
        return "VERSION_MINOR"
    return "VERSION_PATCH"


# ---------------------------------------------------------------------------
# Field diff (recursive)
# ---------------------------------------------------------------------------

def _diff_fields(
    old_fields: list[FieldDef],
    new_fields: list[FieldDef],
    location_prefix: str,
    items: list[DiffItem],
    context: str,  # "request" | "response" | "query" | "path"
) -> None:
    old_map = {f.name: f for f in old_fields}
    new_map = {f.name: f for f in new_fields}

    old_names = set(old_map)
    new_names = set(new_map)

    removed = old_names - new_names
    added = new_names - old_names
    common = old_names & new_names

    # Rename detection: exactly one removed + one added with the same type under same parent
    if len(removed) == 1 and len(added) == 1:
        r_name = next(iter(removed))
        a_name = next(iter(added))
        r_field = old_map[r_name]
        a_field = new_map[a_name]
        if r_field.type == a_field.type:
            loc = f"{location_prefix}.{r_name}→{a_name}"
            items.append(DiffItem(
                severity="CRITICAL",
                kind="FIELD_RENAMED",
                location=f"{location_prefix}.{r_name}",
                message=f"Field `{r_name}` renamed to `{a_name}`",
                before=r_name,
                after=a_name,
            ))
            removed = set()
            added = set()

    # Remaining removals
    for name in sorted(removed):
        f = old_map[name]
        loc = f"{location_prefix}.{name}"
        items.append(DiffItem(
            severity="CRITICAL",
            kind="FIELD_REMOVED",
            location=loc,
            message=f"Field `{name}` removed",
            before=name,
        ))

    # Remaining additions
    for name in sorted(added):
        f = new_map[name]
        loc = f"{location_prefix}.{name}"
        if context in ("request", "query", "path") and f.required:
            items.append(DiffItem(
                severity="CRITICAL",
                kind="FIELD_ADDED_REQUIRED",
                location=loc,
                message=f"Required field `{name}` added",
                after=name,
            ))
        else:
            items.append(DiffItem(
                severity="STANDARD",
                kind="FIELD_ADDED_OPTIONAL",
                location=loc,
                message=f"Optional field `{name}` added",
                after=name,
            ))

    # Common fields — check mutations
    for name in sorted(common):
        of = old_map[name]
        nf = new_map[name]
        loc = f"{location_prefix}.{name}"

        # Type change
        if of.type != nf.type:
            items.append(DiffItem(
                severity="CRITICAL",
                kind="FIELD_TYPE_CHANGED",
                location=loc,
                message=f"Field `{name}` type changed from `{of.type}` to `{nf.type}`",
                before=of.type,
                after=nf.type,
            ))

        # items_type change (array element type)
        if of.items_type != nf.items_type and (of.items_type or nf.items_type):
            items.append(DiffItem(
                severity="CRITICAL",
                kind="FIELD_TYPE_CHANGED",
                location=f"{loc}.items_type",
                message=f"Array item type changed from `{of.items_type}` to `{nf.items_type}`",
                before=str(of.items_type),
                after=str(nf.items_type),
            ))

        # required change
        if context in ("request", "query", "path"):
            if not of.required and nf.required:
                items.append(DiffItem(
                    severity="CRITICAL",
                    kind="FIELD_MADE_REQUIRED",
                    location=loc,
                    message=f"Field `{name}` changed from optional to required",
                ))
            elif of.required and not nf.required:
                items.append(DiffItem(
                    severity="STANDARD",
                    kind="FIELD_MADE_OPTIONAL",
                    location=loc,
                    message=f"Field `{name}` changed from required to optional",
                ))
        else:
            # response field required/optional changes are STANDARD
            if of.required != nf.required:
                items.append(DiffItem(
                    severity="STANDARD",
                    kind="FIELD_MADE_OPTIONAL",
                    location=loc,
                    message=f"Response field `{name}` required status changed",
                ))

        # enum changes
        old_enum = set(of.enum or [])
        new_enum = set(nf.enum or [])
        for val in sorted(old_enum - new_enum):
            items.append(DiffItem(
                severity="CRITICAL",
                kind="ENUM_VALUE_REMOVED",
                location=f"{loc}.enum",
                message=f"Enum value `{val}` removed from `{name}`",
                before=val,
            ))
        for val in sorted(new_enum - old_enum):
            items.append(DiffItem(
                severity="STANDARD",
                kind="ENUM_VALUE_ADDED",
                location=f"{loc}.enum",
                message=f"Enum value `{val}` added to `{name}`",
                after=val,
            ))

        # Description / example change → SILENT
        if of.description != nf.description or of.example != nf.example:
            items.append(DiffItem(
                severity="SILENT",
                kind="DESCRIPTION_CHANGED",
                location=loc,
                message=f"Field `{name}` description or example changed",
            ))

        # Recurse into children (object / array of objects)
        if of.type in ("object", "array") or nf.type in ("object", "array"):
            child_ctx = context
            _diff_fields(of.children, nf.children, loc, items, child_ctx)


# ---------------------------------------------------------------------------
# Header diff
# ---------------------------------------------------------------------------

def _diff_headers(
    old_headers: list[HeaderDef],
    new_headers: list[HeaderDef],
    location_prefix: str,
    items: list[DiffItem],
) -> None:
    old_map = {h.name: h for h in old_headers}
    new_map = {h.name: h for h in new_headers}

    for name in sorted(set(old_map) - set(new_map)):
        items.append(DiffItem(
            severity="STANDARD",
            kind="HEADER_REMOVED",
            location=f"{location_prefix}.header.{name}",
            message=f"Header `{name}` removed",
            before=name,
        ))

    for name in sorted(set(new_map) - set(old_map)):
        h = new_map[name]
        if h.required:
            items.append(DiffItem(
                severity="CRITICAL",
                kind="HEADER_ADDED_REQUIRED",
                location=f"{location_prefix}.header.{name}",
                message=f"Required header `{name}` added",
                after=name,
            ))
        else:
            items.append(DiffItem(
                severity="STANDARD",
                kind="HEADER_ADDED_OPTIONAL",
                location=f"{location_prefix}.header.{name}",
                message=f"Optional header `{name}` added",
                after=name,
            ))

    for name in sorted(set(old_map) & set(new_map)):
        oh = old_map[name]
        nh = new_map[name]
        if not oh.required and nh.required:
            items.append(DiffItem(
                severity="CRITICAL",
                kind="HEADER_MADE_REQUIRED",
                location=f"{location_prefix}.header.{name}",
                message=f"Header `{name}` changed from optional to required",
            ))
        if oh.description != nh.description or oh.example != nh.example:
            items.append(DiffItem(
                severity="SILENT",
                kind="DESCRIPTION_CHANGED",
                location=f"{location_prefix}.header.{name}",
                message=f"Header `{name}` description or example changed",
            ))


# ---------------------------------------------------------------------------
# Body / sample diff
# ---------------------------------------------------------------------------

def _diff_body(
    old_body: BodyDef | None,
    new_body: BodyDef | None,
    location_prefix: str,
    items: list[DiffItem],
    context: str,
) -> None:
    if old_body is None and new_body is None:
        return

    if old_body is not None and new_body is None:
        items.append(DiffItem(
            severity="CRITICAL",
            kind="FIELD_REMOVED",
            location=f"{location_prefix}.body",
            message="Request/response body removed",
        ))
        return

    if old_body is None and new_body is not None:
        items.append(DiffItem(
            severity="STANDARD",
            kind="FIELD_ADDED_OPTIONAL",
            location=f"{location_prefix}.body",
            message="Request/response body added",
        ))
        return

    if old_body.content_type != new_body.content_type:
        items.append(DiffItem(
            severity="CRITICAL",
            kind="CONTENT_TYPE_CHANGED",
            location=f"{location_prefix}.body.content_type",
            message=f"Content-Type changed from `{old_body.content_type}` to `{new_body.content_type}`",
            before=old_body.content_type,
            after=new_body.content_type,
        ))

    if old_body.xml_root != new_body.xml_root and (old_body.xml_root or new_body.xml_root):
        items.append(DiffItem(
            severity="CRITICAL",
            kind="CONTENT_TYPE_CHANGED",
            location=f"{location_prefix}.body.xml_root",
            message=f"XML root changed from `{old_body.xml_root}` to `{new_body.xml_root}`",
            before=str(old_body.xml_root),
            after=str(new_body.xml_root),
        ))

    _diff_fields(
        old_body.fields, new_body.fields,
        f"{location_prefix}.body",
        items,
        context,
    )

    # Sample text diff
    def _norm(s: str | None) -> str:
        import re
        return re.sub(r"\s+", "", s or "")

    if _norm(old_body.sample) != _norm(new_body.sample):
        items.append(DiffItem(
            severity="STANDARD",
            kind="SAMPLE_CHANGED",
            location=f"{location_prefix}.body.sample",
            message="Sample payload changed",
        ))


# ---------------------------------------------------------------------------
# Endpoint diff
# ---------------------------------------------------------------------------

def _diff_responses(
    old_ep: Endpoint,
    new_ep: Endpoint,
    ep_label: str,
    items: list[DiffItem],
) -> None:
    old_map = {r.status: r for r in old_ep.responses}
    new_map = {r.status: r for r in new_ep.responses}

    for status in sorted(set(old_map) - set(new_map)):
        items.append(DiffItem(
            severity="CRITICAL",
            kind="RESPONSE_STATUS_REMOVED",
            location=f"{ep_label}.response[{status}]",
            message=f"Response status {status} removed",
            before=str(status),
        ))

    for status in sorted(set(new_map) - set(old_map)):
        items.append(DiffItem(
            severity="STANDARD",
            kind="RESPONSE_STATUS_ADDED",
            location=f"{ep_label}.response[{status}]",
            message=f"Response status {status} added",
            after=str(status),
        ))

    for status in sorted(set(old_map) & set(new_map)):
        old_r = old_map[status]
        new_r = new_map[status]
        if old_r.description != new_r.description:
            items.append(DiffItem(
                severity="SILENT",
                kind="DESCRIPTION_CHANGED",
                location=f"{ep_label}.response[{status}]",
                message=f"Response {status} description changed",
            ))
        _diff_body(old_r.body, new_r.body, f"{ep_label}.response[{status}]", items, "response")


def _diff_endpoints(
    old_map: dict[str, Endpoint],
    new_map: dict[str, Endpoint],
    items: list[DiffItem],
) -> None:
    old_ids = set(old_map)
    new_ids = set(new_map)

    # Removed endpoints
    for eid in sorted(old_ids - new_ids):
        ep = old_map[eid]
        label = f"{ep.method} {ep.path}"
        items.append(DiffItem(
            severity="CRITICAL",
            kind="ENDPOINT_REMOVED",
            location=label,
            message=f"Endpoint `{label}` removed",
            before=label,
        ))

    # Added endpoints
    for eid in sorted(new_ids - old_ids):
        ep = new_map[eid]
        label = f"{ep.method} {ep.path}"
        items.append(DiffItem(
            severity="STANDARD",
            kind="ENDPOINT_ADDED",
            location=label,
            message=f"Endpoint `{label}` added",
            after=label,
        ))

    # Changed endpoints
    for eid in sorted(old_ids & new_ids):
        old_ep = old_map[eid]
        new_ep = new_map[eid]
        old_label = f"{old_ep.method} {old_ep.path}"
        new_label = f"{new_ep.method} {new_ep.path}"

        if old_ep.path != new_ep.path:
            items.append(DiffItem(
                severity="CRITICAL",
                kind="ENDPOINT_PATH_CHANGED",
                location=old_label,
                message=f"Endpoint path changed from `{old_ep.path}` to `{new_ep.path}`",
                before=old_ep.path,
                after=new_ep.path,
            ))

        if old_ep.method != new_ep.method:
            items.append(DiffItem(
                severity="CRITICAL",
                kind="ENDPOINT_METHOD_CHANGED",
                location=old_label,
                message=f"Endpoint method changed from `{old_ep.method}` to `{new_ep.method}`",
                before=old_ep.method,
                after=new_ep.method,
            ))

        ep_label = new_label

        if old_ep.summary != new_ep.summary or old_ep.description != new_ep.description:
            items.append(DiffItem(
                severity="SILENT",
                kind="DESCRIPTION_CHANGED",
                location=f"{ep_label}.summary",
                message=f"Endpoint `{ep_label}` summary or description changed",
            ))

        # Path params
        _diff_fields(old_ep.path_params, new_ep.path_params, f"{ep_label} › path", items, "path")

        # Query params
        _diff_fields(old_ep.query_params, new_ep.query_params, f"{ep_label} › query", items, "query")

        # Headers
        _diff_headers(old_ep.headers, new_ep.headers, ep_label, items)

        # Request body (not for GET/DELETE)
        if new_ep.method not in ("GET", "DELETE"):
            _diff_body(old_ep.request, new_ep.request, f"{ep_label} › request", items, "request")

        # Responses
        _diff_responses(old_ep, new_ep, ep_label, items)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def diff_documents(old: ApiDocument, new: ApiDocument) -> DiffVerdict:
    """
    Computes a full structural diff between two ApiDocuments.
    watcher_count and recipients_preview are set to 0/[] — the caller (router) fills them.
    """
    items: list[DiffItem] = []

    # Name change
    if old.name != new.name:
        items.append(DiffItem(
            severity="STANDARD",
            kind="NAME_CHANGED",
            location="name",
            message=f"API name changed from `{old.name}` to `{new.name}`",
            before=old.name,
            after=new.name,
        ))

    # Description change
    if old.description != new.description:
        items.append(DiffItem(
            severity="SILENT",
            kind="DESCRIPTION_CHANGED",
            location="description",
            message="API description changed",
        ))

    # Base URL change
    if old.base_url != new.base_url:
        items.append(DiffItem(
            severity="CRITICAL",
            kind="BASE_URL_CHANGED",
            location="base_url",
            message=f"Base URL changed from `{old.base_url}` to `{new.base_url}`",
            before=old.base_url,
            after=new.base_url,
        ))

    # Auth changes
    if old.auth.type != new.auth.type:
        items.append(DiffItem(
            severity="CRITICAL",
            kind="AUTH_CHANGED",
            location="auth.type",
            message=f"Auth type changed from `{old.auth.type}` to `{new.auth.type}`",
            before=old.auth.type,
            after=new.auth.type,
        ))
    elif old.auth.header_name != new.auth.header_name:
        items.append(DiffItem(
            severity="CRITICAL",
            kind="AUTH_CHANGED",
            location="auth.header_name",
            message=f"Auth header changed from `{old.auth.header_name}` to `{new.auth.header_name}`",
            before=str(old.auth.header_name),
            after=str(new.auth.header_name),
        ))
    if old.auth.description != new.auth.description or old.auth.example_value != new.auth.example_value:
        items.append(DiffItem(
            severity="SILENT",
            kind="DESCRIPTION_CHANGED",
            location="auth",
            message="Auth description or example changed",
        ))

    # Endpoints
    old_map = {ep.id: ep for ep in old.endpoints}
    new_map = {ep.id: ep for ep in new.endpoints}
    _diff_endpoints(old_map, new_map, items)

    # Version diff item
    ver_kind = _version_kind(old.version, new.version)
    if ver_kind:
        sev = "CRITICAL" if ver_kind == "VERSION_MAJOR" else "STANDARD"
        items.append(DiffItem(
            severity=sev,
            kind=ver_kind,
            location="version",
            message=f"Version changed from `{old.version}` to `{new.version}`",
            before=old.version,
            after=new.version,
        ))

    has_changes = len(items) > 0

    if not has_changes:
        detected_severity = "SILENT"
    else:
        detected_severity = max(
            (i.severity for i in items),
            key=lambda s: _SEV_ORDER.get(s, 0),
        )

    # Build diff_summary
    critical_count = sum(1 for i in items if i.severity == "CRITICAL")
    standard_count = sum(1 for i in items if i.severity == "STANDARD")
    silent_count = sum(1 for i in items if i.severity == "SILENT")
    summary_lines = [f"{critical_count} breaking, {standard_count} non-breaking, {silent_count} editorial changes"]
    for i in items:
        prefix = {"CRITICAL": "BREAKING", "STANDARD": "NON-BREAKING", "SILENT": "EDITORIAL"}.get(i.severity, i.severity)
        summary_lines.append(f"- [{prefix}] {i.message} ({i.location})")
    diff_summary = "\n".join(summary_lines)

    # Version hints
    suggested_version: str | None = None
    version_warning: str | None = None
    old_v = _parse_version(old.version)
    new_v = _parse_version(new.version)
    if detected_severity == "CRITICAL" and new_v[0] == old_v[0]:
        suggested_version = f"v{old_v[0] + 1}.0"
        version_warning = "Breaking change without a major version bump"
    elif detected_severity == "STANDARD" and new_v == old_v:
        suggested_version = f"v{old_v[0]}.{old_v[1] + 1}"
        version_warning = "Non-breaking change without a version bump"

    default_notify = detected_severity in ("CRITICAL", "STANDARD")

    return DiffVerdict(
        has_changes=has_changes,
        detected_severity=detected_severity,
        items=items,
        diff_summary=diff_summary,
        default_notify=default_notify,
        version_from=old.version,
        version_to=new.version,
        suggested_version=suggested_version,
        version_warning=version_warning,
        watcher_count=0,          # filled by router
        recipients_preview=[],    # filled by router
        base_revision=0,          # filled by router
    )
