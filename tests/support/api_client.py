"""Small typed wrapper around the REST API, used by API tests and for UI test setup."""

from __future__ import annotations

import httpx

from .factories import editable, zone_payload
from .users import Account


class AirspaceApi:
    def __init__(self, base_url: str, account: Account | None = None):
        self.http = httpx.Client(base_url=base_url, timeout=10)
        self.account = account
        if account:
            self.login(account)

    def close(self) -> None:
        self.http.close()

    # ----- auth -----
    def login(self, account: Account) -> httpx.Response:
        response = self.http.post("/api/auth/login", json={"username": account.username, "password": account.password})
        response.raise_for_status()
        self.http.headers["Authorization"] = f"Bearer {response.json()['token']}"
        return response

    # ----- raw calls (return the response, tests assert on status) -----
    def list_zones(self, **params) -> httpx.Response:
        return self.http.get("/api/zones", params=params)

    def get_zone(self, zone_id: str) -> httpx.Response:
        return self.http.get(f"/api/zones/{zone_id}")

    def history(self, zone_id: str) -> httpx.Response:
        return self.http.get(f"/api/zones/{zone_id}/history")

    def create(self, data: dict | None = None) -> httpx.Response:
        return self.http.post("/api/zones", json=data if data is not None else zone_payload())

    def update_draft(self, zone_id: str, data: dict, base_revision: int) -> httpx.Response:
        return self.http.put(f"/api/zones/{zone_id}/draft", json={**data, "base_revision": base_revision})

    def discard(self, zone_id: str, base_revision: int) -> httpx.Response:
        return self.http.post(f"/api/zones/{zone_id}/discard", json={"base_revision": base_revision})

    def publish(self, zone_id: str, base_revision: int) -> httpx.Response:
        return self.http.post(f"/api/zones/{zone_id}/publish", json={"base_revision": base_revision})

    # ----- helpers for test setup (fail loudly if the precondition can't be built) -----
    def zone(self, zone_id: str) -> dict:
        response = self.get_zone(zone_id)
        response.raise_for_status()
        return response.json()

    def create_ok(self, **overrides) -> dict:
        response = self.create(zone_payload(**overrides))
        assert response.status_code == 201, response.text
        return response.json()

    def change_ok(self, zone_id: str, **changes) -> dict:
        zone = self.zone(zone_id)
        response = self.update_draft(zone_id, {**editable(zone), **changes}, zone["revision"])
        assert response.status_code == 200, response.text
        return response.json()

    def publish_ok(self, zone_id: str) -> dict:
        response = self.publish(zone_id, self.zone(zone_id)["revision"])
        assert response.status_code == 200, response.text
        return response.json()
