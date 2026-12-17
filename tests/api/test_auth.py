"""Authentication and session handling."""

import pytest

from support.api_client import AirspaceApi
from support.users import APPROVER, EDITOR, VIEWER

pytestmark = pytest.mark.api


@pytest.mark.smoke
@pytest.mark.req("REQ-001")
@pytest.mark.parametrize("account", [VIEWER, EDITOR, APPROVER], ids=lambda a: a.role)
def test_valid_credentials_return_token_and_role(anonymous, account):
    """Login with valid credentials returns a session token and the user's role."""
    response = anonymous.http.post("/api/auth/login", json={"username": account.username, "password": account.password})

    assert response.status_code == 200
    body = response.json()
    assert body["token"]
    assert body["user"] == {
        "username": account.username,
        "display_name": account.display_name,
        "role": account.role,
    }


@pytest.mark.req("REQ-001")
@pytest.mark.parametrize(
    ("username", "password"),
    [("viewer", "wrong-password"), ("nobody", "viewer123"), ("viewer", ""), ("", "")],
    ids=["wrong-password", "unknown-user", "empty-password", "empty-both"],
)
def test_invalid_credentials_rejected_with_generic_message(anonymous, username, password):
    """Invalid credentials give 401 with the same message, whether or not the user exists."""
    response = anonymous.http.post("/api/auth/login", json={"username": username, "password": password})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username or password"


@pytest.mark.req("REQ-001", "REQ-005")
def test_token_is_invalid_after_logout(server, reset_data):
    """After logout the old token is refused."""
    client = AirspaceApi(server.url, VIEWER)
    assert client.list_zones().status_code == 200

    assert client.http.post("/api/auth/logout").status_code == 204

    assert client.list_zones().status_code == 401
    client.close()


@pytest.mark.smoke
@pytest.mark.req("REQ-005")
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/me"),
        ("GET", "/api/zones"),
        ("GET", "/api/zones/ZN-0001"),
        ("GET", "/api/zones/ZN-0001/history"),
        ("POST", "/api/zones"),
        ("PUT", "/api/zones/ZN-0001/draft"),
        ("POST", "/api/zones/ZN-0001/discard"),
        ("POST", "/api/zones/ZN-0001/publish"),
    ],
)
@pytest.mark.parametrize("token", [None, "forged-token"], ids=["no-token", "forged-token"])
def test_data_endpoints_require_valid_session(anonymous, method, path, token):
    """Every data endpoint answers 401 without a valid session token."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}

    response = anonymous.http.request(method, path, headers=headers, json={})

    assert response.status_code == 401
