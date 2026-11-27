"""
Tests for services/diff_engine.py — one test per diff kind + mixed + no-op.
Uses the Lot Yield spec as the base document.
"""
import copy
import pytest
from app.schemas import ApiDocument, Endpoint, FieldDef, AuthSpec, BodyDef, ResponseDef
from app.services.diff_engine import diff_documents


def _lot_yield_doc() -> ApiDocument:
    """Minimal Lot Yield doc that exercises most diff rules."""
    return ApiDocument.model_validate({
        "name": "Lot Yield Status API",
        "description": "Query fab lot yield data.",
        "base_url": "http://localhost:8000/mock/fab/lot-yield",
        "version": "v2.1",
        "auth": {
            "type": "api_key",
            "header_name": "X-API-Key",
            "description": "API key",
            "example_value": "demo-key-123",
        },
        "endpoints": [
            {
                "id": "ep-get",
                "method": "GET",
                "path": "/lots/{lot_id}/yield",
                "summary": "Get lot yield",
                "description": "",
                "path_params": [{"name": "lot_id", "type": "string", "required": True}],
                "query_params": [{"name": "include_bins", "type": "boolean", "required": False}],
                "headers": [],
                "request": None,
                "responses": [
                    {
                        "status": 200,
                        "description": "OK",
                        "body": {
                            "content_type": "application/json",
                            "fields": [
                                {"name": "lot_id", "type": "string", "required": True},
                                {"name": "yield_pct", "type": "number", "required": True},
                                {"name": "status", "type": "string", "required": True, "enum": ["IN_PROGRESS", "COMPLETE", "ON_HOLD"]},
                            ],
                            "sample": '{"lot_id":"LOT48213","yield_pct":95.3,"status":"COMPLETE"}',
                        },
                    },
                    {"status": 401, "description": "Unauthorized"},
                ],
            },
            {
                "id": "ep-query",
                "method": "POST",
                "path": "/lots/yield/query",
                "summary": "Batch query",
                "description": "",
                "path_params": [],
                "query_params": [],
                "headers": [],
                "request": {
                    "content_type": "application/json",
                    "fields": [
                        {"name": "lot_ids", "type": "array", "required": True},
                        {"name": "fab", "type": "string", "required": True, "enum": ["DFAB", "RFAB", "MFAB"]},
                    ],
                    "sample": '{"lot_ids":["LOT48213"],"fab":"DFAB"}',
                },
                "responses": [
                    {"status": 200, "description": "OK", "body": {"content_type": "application/json", "fields": [{"name": "results", "type": "array", "required": True}]}},
                    {"status": 400, "description": "Bad request"},
                    {"status": 401, "description": "Unauthorized"},
                ],
            },
        ],
    })


def _mutate(base: ApiDocument, fn) -> ApiDocument:
    d = base.model_dump()
    fn(d)
    return ApiDocument.model_validate(d)


# ---------------------------------------------------------------------------
# No-op
# ---------------------------------------------------------------------------

def test_no_changes():
    doc = _lot_yield_doc()
    verdict = diff_documents(doc, doc)
    assert not verdict.has_changes
    assert verdict.detected_severity == "SILENT"
    assert verdict.items == []


# ---------------------------------------------------------------------------
# ENDPOINT_REMOVED
# ---------------------------------------------------------------------------

def test_endpoint_removed():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d["endpoints"].pop())  # remove ep-query
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "ENDPOINT_REMOVED" in kinds
    assert v.detected_severity == "CRITICAL"


# ---------------------------------------------------------------------------
# ENDPOINT_ADDED
# ---------------------------------------------------------------------------

def test_endpoint_added():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d["endpoints"].append({
        "id": "ep-new", "method": "DELETE", "path": "/lots/{lot_id}",
        "summary": "Delete lot", "description": "", "path_params": [], "query_params": [],
        "headers": [], "request": None,
        "responses": [{"status": 204, "description": "Deleted"}],
    }))
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "ENDPOINT_ADDED" in kinds
    assert v.detected_severity == "STANDARD"


# ---------------------------------------------------------------------------
# ENDPOINT_PATH_CHANGED
# ---------------------------------------------------------------------------

def test_endpoint_path_changed():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d["endpoints"].__setitem__(
        0, {**d["endpoints"][0], "path": "/lots/{lot_id}/yield-v2"}
    ))
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "ENDPOINT_PATH_CHANGED" in kinds
    assert v.detected_severity == "CRITICAL"


# ---------------------------------------------------------------------------
# ENDPOINT_METHOD_CHANGED
# ---------------------------------------------------------------------------

def test_endpoint_method_changed():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d["endpoints"].__setitem__(
        1, {**d["endpoints"][1], "method": "PUT"}
    ))
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "ENDPOINT_METHOD_CHANGED" in kinds
    assert v.detected_severity == "CRITICAL"


# ---------------------------------------------------------------------------
# FIELD_REMOVED (the breaking-update demo path)
# ---------------------------------------------------------------------------

def test_field_removed_response():
    old = _lot_yield_doc()

    def remove_yield_pct(d):
        ep = d["endpoints"][0]
        body = ep["responses"][0]["body"]
        body["fields"] = [f for f in body["fields"] if f["name"] != "yield_pct"]

    new = _mutate(old, remove_yield_pct)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "FIELD_REMOVED" in kinds
    assert v.detected_severity == "CRITICAL"
    removed_item = next(i for i in v.items if i.kind == "FIELD_REMOVED")
    assert "yield_pct" in removed_item.message


# ---------------------------------------------------------------------------
# FIELD_RENAMED (rename detection)
# ---------------------------------------------------------------------------

def test_field_renamed():
    old = _lot_yield_doc()

    def rename_yield_pct(d):
        ep = d["endpoints"][0]
        body = ep["responses"][0]["body"]
        for f in body["fields"]:
            if f["name"] == "yield_pct":
                f["name"] = "yield_percent"

    new = _mutate(old, rename_yield_pct)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    # Should detect FIELD_RENAMED, not separate REMOVED + ADDED
    assert "FIELD_RENAMED" in kinds
    assert "FIELD_REMOVED" not in kinds
    assert "FIELD_ADDED_OPTIONAL" not in kinds
    assert v.detected_severity == "CRITICAL"


# ---------------------------------------------------------------------------
# FIELD_TYPE_CHANGED
# ---------------------------------------------------------------------------

def test_field_type_changed():
    old = _lot_yield_doc()

    def change_type(d):
        d["endpoints"][0]["responses"][0]["body"]["fields"][1]["type"] = "string"  # yield_pct: number -> string

    new = _mutate(old, change_type)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "FIELD_TYPE_CHANGED" in kinds
    assert v.detected_severity == "CRITICAL"


# ---------------------------------------------------------------------------
# FIELD_ADDED_REQUIRED (request field)
# ---------------------------------------------------------------------------

def test_field_added_required_request():
    old = _lot_yield_doc()

    def add_required_field(d):
        d["endpoints"][1]["request"]["fields"].append({
            "name": "priority", "type": "integer", "required": True, "description": "Priority"
        })

    new = _mutate(old, add_required_field)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "FIELD_ADDED_REQUIRED" in kinds
    assert v.detected_severity == "CRITICAL"


# ---------------------------------------------------------------------------
# FIELD_ADDED_OPTIONAL (response field)
# ---------------------------------------------------------------------------

def test_field_added_optional_response():
    old = _lot_yield_doc()

    def add_optional(d):
        d["endpoints"][0]["responses"][0]["body"]["fields"].append({
            "name": "bins", "type": "array", "required": False
        })

    new = _mutate(old, add_optional)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "FIELD_ADDED_OPTIONAL" in kinds
    assert v.detected_severity == "STANDARD"


# ---------------------------------------------------------------------------
# FIELD_MADE_REQUIRED
# ---------------------------------------------------------------------------

def test_field_made_required():
    old = _lot_yield_doc()

    def make_required(d):
        for f in d["endpoints"][0]["query_params"]:
            if f["name"] == "include_bins":
                f["required"] = True

    new = _mutate(old, make_required)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "FIELD_MADE_REQUIRED" in kinds
    assert v.detected_severity == "CRITICAL"


# ---------------------------------------------------------------------------
# FIELD_MADE_OPTIONAL
# ---------------------------------------------------------------------------

def test_field_made_optional():
    old = _lot_yield_doc()

    def make_optional(d):
        for f in d["endpoints"][1]["request"]["fields"]:
            if f["name"] == "fab":
                f["required"] = False

    new = _mutate(old, make_optional)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "FIELD_MADE_OPTIONAL" in kinds
    assert v.detected_severity == "STANDARD"


# ---------------------------------------------------------------------------
# ENUM_VALUE_REMOVED
# ---------------------------------------------------------------------------

def test_enum_value_removed():
    old = _lot_yield_doc()

    def remove_enum(d):
        for f in d["endpoints"][0]["responses"][0]["body"]["fields"]:
            if f["name"] == "status":
                f["enum"].remove("ON_HOLD")

    new = _mutate(old, remove_enum)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "ENUM_VALUE_REMOVED" in kinds
    assert v.detected_severity == "CRITICAL"


# ---------------------------------------------------------------------------
# ENUM_VALUE_ADDED
# ---------------------------------------------------------------------------

def test_enum_value_added():
    old = _lot_yield_doc()

    def add_enum(d):
        for f in d["endpoints"][1]["request"]["fields"]:
            if f["name"] == "fab":
                f["enum"].append("AFAB")

    new = _mutate(old, add_enum)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "ENUM_VALUE_ADDED" in kinds
    assert v.detected_severity == "STANDARD"


# ---------------------------------------------------------------------------
# AUTH_CHANGED
# ---------------------------------------------------------------------------

def test_auth_type_changed():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d["auth"].update({"type": "bearer", "header_name": "Authorization"}))
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "AUTH_CHANGED" in kinds
    assert v.detected_severity == "CRITICAL"


def test_auth_header_changed():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d["auth"].update({"header_name": "X-Custom-Key"}))
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "AUTH_CHANGED" in kinds
    assert v.detected_severity == "CRITICAL"


# ---------------------------------------------------------------------------
# BASE_URL_CHANGED
# ---------------------------------------------------------------------------

def test_base_url_changed():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d.update({"base_url": "http://localhost:8000/mock/fab/lot-yield-v3"}))
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "BASE_URL_CHANGED" in kinds
    assert v.detected_severity == "CRITICAL"


# ---------------------------------------------------------------------------
# CONTENT_TYPE_CHANGED
# ---------------------------------------------------------------------------

def test_content_type_changed():
    old = _lot_yield_doc()

    def change_ct(d):
        d["endpoints"][1]["request"]["content_type"] = "application/xml"
        d["endpoints"][1]["request"]["xml_root"] = "Query"

    new = _mutate(old, change_ct)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "CONTENT_TYPE_CHANGED" in kinds
    assert v.detected_severity == "CRITICAL"


# ---------------------------------------------------------------------------
# RESPONSE_STATUS_REMOVED
# ---------------------------------------------------------------------------

def test_response_status_removed():
    old = _lot_yield_doc()

    def remove_status(d):
        ep = d["endpoints"][1]
        ep["responses"] = [r for r in ep["responses"] if r["status"] != 400]

    new = _mutate(old, remove_status)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "RESPONSE_STATUS_REMOVED" in kinds
    assert v.detected_severity == "CRITICAL"


# ---------------------------------------------------------------------------
# RESPONSE_STATUS_ADDED
# ---------------------------------------------------------------------------

def test_response_status_added():
    old = _lot_yield_doc()

    def add_status(d):
        d["endpoints"][0]["responses"].append({"status": 429, "description": "Rate limited"})

    new = _mutate(old, add_status)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "RESPONSE_STATUS_ADDED" in kinds
    assert v.detected_severity == "STANDARD"


# ---------------------------------------------------------------------------
# VERSION_MAJOR / VERSION_MINOR / VERSION_PATCH
# ---------------------------------------------------------------------------

def test_version_major():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d.update({"version": "v3.0"}))
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "VERSION_MAJOR" in kinds
    assert v.detected_severity == "CRITICAL"


def test_version_minor():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d.update({"version": "v2.2"}))
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "VERSION_MINOR" in kinds
    assert v.detected_severity == "STANDARD"


def test_version_patch():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d.update({"version": "v2.1.1"}))
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "VERSION_PATCH" in kinds
    assert v.detected_severity == "STANDARD"


# ---------------------------------------------------------------------------
# NAME_CHANGED
# ---------------------------------------------------------------------------

def test_name_changed():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d.update({"name": "Lot Yield API v2"}))
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "NAME_CHANGED" in kinds
    assert v.detected_severity == "STANDARD"


# ---------------------------------------------------------------------------
# DESCRIPTION_CHANGED (SILENT)
# ---------------------------------------------------------------------------

def test_description_changed_silent():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d.update({"description": "Updated description"}))
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "DESCRIPTION_CHANGED" in kinds
    assert v.detected_severity == "SILENT"


# ---------------------------------------------------------------------------
# SAMPLE_CHANGED
# ---------------------------------------------------------------------------

def test_sample_changed():
    old = _lot_yield_doc()

    def change_sample(d):
        d["endpoints"][0]["responses"][0]["body"]["sample"] = '{"lot_id":"LOT99999","yield_pct":88.0,"status":"COMPLETE"}'

    new = _mutate(old, change_sample)
    v = diff_documents(old, new)
    kinds = [i.kind for i in v.items]
    assert "SAMPLE_CHANGED" in kinds
    assert v.detected_severity == "STANDARD"


# ---------------------------------------------------------------------------
# Mixed: CRITICAL overrides all
# ---------------------------------------------------------------------------

def test_mixed_changes_max_severity():
    old = _lot_yield_doc()

    def apply_mixed(d):
        # SILENT: description change
        d["description"] = "Updated description"
        # STANDARD: add optional response field
        d["endpoints"][0]["responses"][0]["body"]["fields"].append({"name": "extra", "type": "string", "required": False})
        # CRITICAL: remove yield_pct
        d["endpoints"][0]["responses"][0]["body"]["fields"] = [
            f for f in d["endpoints"][0]["responses"][0]["body"]["fields"] if f["name"] != "yield_pct"
        ]

    new = _mutate(old, apply_mixed)
    v = diff_documents(old, new)
    assert v.detected_severity == "CRITICAL"
    sevs = {i.severity for i in v.items}
    assert "CRITICAL" in sevs
    assert "STANDARD" in sevs
    assert "SILENT" in sevs


# ---------------------------------------------------------------------------
# Version hints
# ---------------------------------------------------------------------------

def test_version_hint_critical_no_major_bump():
    old = _lot_yield_doc()

    def remove_field(d):
        d["endpoints"][0]["responses"][0]["body"]["fields"] = [
            f for f in d["endpoints"][0]["responses"][0]["body"]["fields"] if f["name"] != "yield_pct"
        ]
        # Keep version at v2.1 — no major bump

    new = _mutate(old, remove_field)
    v = diff_documents(old, new)
    assert v.detected_severity == "CRITICAL"
    assert v.suggested_version == "v3.0"
    assert v.version_warning is not None


def test_version_hint_standard_no_bump():
    old = _lot_yield_doc()

    def add_optional(d):
        d["endpoints"][0]["responses"][0]["body"]["fields"].append({
            "name": "bins", "type": "array", "required": False
        })
        # Keep version unchanged

    new = _mutate(old, add_optional)
    v = diff_documents(old, new)
    assert v.detected_severity == "STANDARD"
    assert v.suggested_version is not None


def test_no_hint_when_major_bumped():
    old = _lot_yield_doc()

    def remove_and_bump(d):
        d["endpoints"][0]["responses"][0]["body"]["fields"] = [
            f for f in d["endpoints"][0]["responses"][0]["body"]["fields"] if f["name"] != "yield_pct"
        ]
        d["version"] = "v3.0"

    new = _mutate(old, remove_and_bump)
    v = diff_documents(old, new)
    assert v.detected_severity == "CRITICAL"
    assert v.suggested_version is None
    assert v.version_warning is None


# ---------------------------------------------------------------------------
# default_notify
# ---------------------------------------------------------------------------

def test_default_notify_critical():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d["endpoints"][0]["responses"][0]["body"]["fields"].__delitem__(1))
    v = diff_documents(old, new)
    assert v.default_notify is True


def test_default_notify_silent():
    old = _lot_yield_doc()
    new = _mutate(old, lambda d: d.update({"description": "Changed"}))
    v = diff_documents(old, new)
    assert v.default_notify is False
