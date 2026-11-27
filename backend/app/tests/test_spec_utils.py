from ..services.spec_utils import slugify, parse_version, validate_document
from .. import schemas

def test_slugify():
    assert slugify("Lot Yield Status API") == "lot-yield-status-api"

def test_parse_version():
    assert parse_version("v2.1") == (2, 1, 0)
    assert parse_version("v2.1.3") == (2, 1, 3)

def test_validate_document_minimal_valid():
    doc = schemas.ApiDocument(
        name="Test API", description="d", base_url="http://localhost:8000/mock/echo/test",
        version="v1.0", auth={"type": "none"},
        endpoints=[{
            "id": "e1", "method": "GET", "path": "/items/{id}", "summary": "get item",
            "path_params": [{"name": "id", "type": "string", "required": True}],
            "responses": [{"status": 200, "description": "ok"}],
        }],
    )
    assert validate_document(doc) == []

def test_validate_document_get_with_body_fails():
    doc = schemas.ApiDocument(
        name="Test API", description="d", base_url="http://localhost:8000/mock/echo/test",
        version="v1.0", auth={"type": "none"},
        endpoints=[{
            "id": "e1", "method": "GET", "path": "/items", "summary": "get item",
            "request": {"content_type": "application/json", "fields": []},
            "responses": [{"status": 200, "description": "ok"}],
        }],
    )
    issues = validate_document(doc)
    assert any("request" in i.path for i in issues)
