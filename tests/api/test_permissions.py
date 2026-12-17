"""Role-based access control, tested as a full role x action matrix.

The matrix is the specification: adding a role or an endpoint means adding a row
here, and every cell is a separate test case in the report.
"""

import pytest

from support.api_client import AirspaceApi
from support.factories import editable, zone_payload
from support.users import BY_ROLE

pytestmark = pytest.mark.api

ALLOWED, FORBIDDEN = "allowed", "forbidden"

# action -> expected outcome per role
MATRIX = {
    "list zones":    {"viewer": ALLOWED,   "editor": ALLOWED,   "approver": ALLOWED},
    "read zone":     {"viewer": ALLOWED,   "editor": ALLOWED,   "approver": ALLOWED},
    "read history":  {"viewer": ALLOWED,   "editor": ALLOWED,   "approver": ALLOWED},
    "create zone":   {"viewer": FORBIDDEN, "editor": ALLOWED,   "approver": FORBIDDEN},
    "change draft":  {"viewer": FORBIDDEN, "editor": ALLOWED,   "approver": FORBIDDEN},
    "discard draft": {"viewer": FORBIDDEN, "editor": ALLOWED,   "approver": FORBIDDEN},
    "publish draft": {"viewer": FORBIDDEN, "editor": FORBIDDEN, "approver": ALLOWED},
}  # fmt: skip

REQS_BY_ROLE = {"viewer": "REQ-002", "editor": "REQ-003", "approver": "REQ-004"}

# ZN-0004 is published and has a pending draft in the seed data.
ZONE = "ZN-0004"


def _perform(client: AirspaceApi, action: str):
    zone = client.zone(ZONE)
    revision = zone["revision"]
    data = editable(zone) if zone["draft"] or zone["published"] else None
    return {
        "list zones": lambda: client.list_zones(),
        "read zone": lambda: client.get_zone(ZONE),
        "read history": lambda: client.history(ZONE),
        "create zone": lambda: client.create(zone_payload()),
        "change draft": lambda: client.update_draft(ZONE, {**data, "upper_ft": 7000}, revision),
        "discard draft": lambda: client.discard(ZONE, revision),
        "publish draft": lambda: client.publish(ZONE, revision),
    }[action]()


CASES = [
    pytest.param(role, action, expected, marks=pytest.mark.req(REQS_BY_ROLE[role]), id=f"{role}-{action}")
    for action, roles in MATRIX.items()
    for role, expected in roles.items()
]


@pytest.mark.parametrize(("role", "action", "expected"), CASES)
def test_role_permission_matrix(server, reset_data, role, action, expected):
    """Each role can perform exactly the actions the permission matrix allows."""
    client = AirspaceApi(server.url, BY_ROLE[role])

    response = _perform(client, action)

    if expected == ALLOWED:
        assert response.status_code in (200, 201, 204), response.text
    else:
        assert response.status_code == 403, response.text
        assert "not allowed" in response.json()["detail"]
    client.close()


@pytest.mark.req("REQ-002")
def test_viewer_never_sees_drafts(viewer):
    """Viewers get only published zones; draft-only zones are invisible and draft data is stripped."""
    zones = viewer.list_zones().json()

    ids = {z["id"] for z in zones}
    assert "ZN-0005" not in ids, "a draft-only zone was visible to a viewer"
    assert all(z["draft"] is None for z in zones)
    assert all(z["status"] == "PUBLISHED" for z in zones)
    assert viewer.get_zone("ZN-0005").status_code == 404


@pytest.mark.req("REQ-002", "REQ-010")
def test_viewer_sees_published_data_while_draft_pending(viewer, editor):
    """While a change is pending, viewers keep seeing the published values."""
    editor.change_ok("ZN-0001", upper_ft=3500)

    zone = viewer.zone("ZN-0001")

    assert zone["published"]["upper_ft"] == 2500
    assert zone["draft"] is None
