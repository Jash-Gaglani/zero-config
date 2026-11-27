import re
from datetime import datetime
from .. import models, schemas

AID_RE = re.compile(r"^a\d{7}$")
VERSION_RE = re.compile(r"^v(\d+)\.(\d+)(?:\.(\d+))?$")
FIELD_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_\-]*$")
PATH_PARAM_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")


def slugify(name: str) -> str:
    s = name.strip().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return s.strip("-")


def parse_version(v: str) -> tuple[int, int, int]:
    m = VERSION_RE.match(v)
    if not m:
        raise ValueError(f"Invalid version string: {v}")
    major, minor, patch = m.groups()
    return int(major), int(minor), int(patch or 0)


def api_document_from_row(api: models.Api) -> schemas.ApiDocument:
    spec = api.spec or {}
    return schemas.ApiDocument(
        name=api.name,
        description=api.description or "",
        base_url=api.base_url,
        version=api.version,
        auth=spec.get("auth", {"type": "none"}),
        endpoints=spec.get("endpoints", []),
    )


def validate_document(doc: schemas.ApiDocument) -> list[schemas.ValidationIssue]:
    issues: list[schemas.ValidationIssue] = []

    if not (3 <= len(doc.name.strip()) <= 80):
        issues.append(schemas.ValidationIssue(path="name", message="Name must be 3-80 characters"))

    if not re.match(r"^https?://", doc.base_url):
        issues.append(schemas.ValidationIssue(path="base_url", message="Base URL must start with http:// or https://"))

    if not VERSION_RE.match(doc.version):
        issues.append(schemas.ValidationIssue(path="version", message="Version must match vX.Y or vX.Y.Z"))

    if not doc.endpoints:
        issues.append(schemas.ValidationIssue(path="endpoints", message="At least 1 endpoint is required"))

    seen_method_path = set()
    for i, ep in enumerate(doc.endpoints):
        prefix = f"endpoints[{i}]"

        key = (ep.method, ep.path)
        if key in seen_method_path:
            issues.append(schemas.ValidationIssue(path=f"{prefix}.path", message=f"Duplicate method+path: {ep.method} {ep.path}"))
        seen_method_path.add(key)

        if not ep.path.startswith("/"):
            issues.append(schemas.ValidationIssue(path=f"{prefix}.path", message="Path must start with /"))

        path_tokens = set(PATH_PARAM_RE.findall(ep.path))
        param_names = {p.name for p in ep.path_params}
        if path_tokens != param_names:
            issues.append(schemas.ValidationIssue(
                path=f"{prefix}.path_params",
                message=f"Path params {sorted(param_names)} must exactly match path tokens {sorted(path_tokens)}",
            ))

        if ep.method in ("GET", "DELETE") and ep.request is not None:
            issues.append(schemas.ValidationIssue(path=f"{prefix}.request", message=f"{ep.method} must not have a request body"))

        if ep.request and ep.request.content_type == "application/xml" and not ep.request.xml_root:
            issues.append(schemas.ValidationIssue(path=f"{prefix}.request.xml_root", message="XML body requires xml_root"))

        _validate_fields(ep.request.fields if ep.request else [], f"{prefix}.request.fields", issues)

        if not ep.responses:
            issues.append(schemas.ValidationIssue(path=f"{prefix}.responses", message="At least 1 response is required"))
        seen_status = set()
        for j, resp in enumerate(ep.responses):
            if resp.status in seen_status:
                issues.append(schemas.ValidationIssue(path=f"{prefix}.responses[{j}].status", message="Duplicate response status code"))
            seen_status.add(resp.status)
            if resp.body:
                if resp.body.content_type == "application/xml" and not resp.body.xml_root:
                    issues.append(schemas.ValidationIssue(path=f"{prefix}.responses[{j}].body.xml_root", message="XML body requires xml_root"))
                _validate_fields(resp.body.fields, f"{prefix}.responses[{j}].body.fields", issues)

    return issues


def _validate_fields(fields: list[schemas.FieldDef], path_prefix: str, issues: list):
    seen_names = set()
    for i, f in enumerate(fields):
        fpath = f"{path_prefix}[{i}]"
        if not FIELD_NAME_RE.match(f.name):
            issues.append(schemas.ValidationIssue(path=fpath, message=f"Invalid field name: {f.name}"))
        if f.name in seen_names:
            issues.append(schemas.ValidationIssue(path=fpath, message=f"Duplicate field name: {f.name}"))
        seen_names.add(f.name)
        if f.enum and len(f.enum) != len(set(f.enum)):
            issues.append(schemas.ValidationIssue(path=f"{fpath}.enum", message="Enum values must be unique"))
        if f.children:
            _validate_fields(f.children, f"{fpath}.children", issues)
