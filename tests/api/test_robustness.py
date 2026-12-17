"""Robustness: malformed, oversized and hostile input must give 4xx, never 5xx (REQ-018)."""

import pytest

from support.factories import zone_payload

pytestmark = pytest.mark.api

RAW_BODIES = {
    "empty-body": b"",
    "not-json": b"this is not json",
    "truncated-json": b'{"name": "Broken',
    "json-array": b"[]",
    "json-null": b"null",
    "json-string": b'"zone"',
    "nan-latitude": b'{"name":"NaN zone","type":"CTR","lower_ft":0,"upper_ft":100,'
    b'"coordinates":[[NaN,4],[50,4.1],[49.9,4],[NaN,4]]}',
    "infinity-limit": b'{"name":"Inf zone","type":"CTR","lower_ft":0,"upper_ft":Infinity,'
    b'"coordinates":[[50,4],[50,4.1],[49.9,4],[50,4]]}',
    "deeply-nested": b'{"name":' + b"[" * 5000 + b"]" * 5000 + b"}",
    "binary-garbage": bytes(range(256)),
}


@pytest.mark.req("REQ-018")
@pytest.mark.parametrize("body", RAW_BODIES.values(), ids=RAW_BODIES.keys())
def test_malformed_body_gives_client_error(editor, body):
    """Malformed request bodies are rejected with 4xx."""
    response = editor.http.post("/api/zones", content=body, headers={"Content-Type": "application/json"})

    assert 400 <= response.status_code < 500, f"{response.status_code}: {response.text[:200]}"


@pytest.mark.req("REQ-018")
@pytest.mark.parametrize(
    "overrides",
    [
        {"name": "x" * 100_000},
        {"name": None},
        {"name": 12345},
        {"type": "UNKNOWN"},
        {"type": "ctr"},
        {"coordinates": "50,4;51,4"},
        {"coordinates": [["a", "b"]] * 4},
        {"coordinates": [[50.0, 4.0]] * 100_000},
        {"lower_ft": 10**40},
        {"unexpected_field": "value"},
        {"name": "Zone'; DROP TABLE zones;--"},
        {"name": "<script>alert(1)</script>"},
    ],
    ids=["huge-name", "null-name", "numeric-name", "unknown-type", "lowercase-type",
         "coords-as-string", "coords-not-numbers", "100k-points", "huge-integer",
         "unknown-field", "sql-injection-name", "script-name"],
)  # fmt: skip
def test_wrong_types_and_hostile_values_never_cause_server_error(editor, overrides):
    """Wrongly typed or hostile values never cause a 5xx."""
    response = editor.create(zone_payload(**overrides))

    assert response.status_code < 500, response.text[:200]


@pytest.mark.req("REQ-018", "REQ-008")
def test_injection_like_name_is_stored_as_plain_text(editor):
    """Names that look like SQL or HTML are stored and returned verbatim, not interpreted."""
    name = "<b>Zone</b> ' OR 1=1 --"

    created = editor.create_ok(name=name)

    assert editor.zone(created["id"])["draft"]["name"] == name


@pytest.mark.req("REQ-018")
@pytest.mark.parametrize("zone_id", ["ZN-9999", "../../etc/passwd", "%00", "ZN-0001'--", "x" * 2000])
def test_unknown_or_odd_zone_ids_give_404(viewer, zone_id):
    """Unknown or odd zone IDs in the URL give 404, never 5xx."""
    response = viewer.get_zone(zone_id)

    assert response.status_code == 404


@pytest.mark.req("REQ-018")
def test_wrong_http_method_gives_405(editor):
    """Unsupported methods are refused with 405."""
    assert editor.http.delete("/api/zones/ZN-0001").status_code == 405
