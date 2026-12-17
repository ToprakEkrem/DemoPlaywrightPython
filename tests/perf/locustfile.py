"""Locust load profile for the Airspace Zone Manager API.

Operational profile (assumption, to be confirmed with the client):
  ~80 % of users only consult published data (viewers),
  ~20 % edit drafts (editors).

Run standalone, with the web UI:
  locust -f tests/perf/locustfile.py --host http://127.0.0.1:8000
"""

import random
import uuid

from locust import HttpUser, between, task


def _square(lat: float, lon: float) -> list[list[float]]:
    return [[lat, lon], [lat, lon + 0.05], [lat - 0.05, lon + 0.05], [lat - 0.05, lon], [lat, lon]]


class _LoggedInUser(HttpUser):
    abstract = True
    username = password = ""

    def on_start(self):
        response = self.client.post("/api/auth/login", json={"username": self.username, "password": self.password})
        self.client.headers["Authorization"] = f"Bearer {response.json()['token']}"


class Viewer(_LoggedInUser):
    weight = 4
    wait_time = between(0.5, 1.5)
    username, password = "viewer", "viewer123"  # nosec B105 - demo account

    @task(5)
    def list_zones(self):
        self.client.get("/api/zones", name="/api/zones")

    @task(3)
    def zone_detail(self):
        zone_id = random.choice(["ZN-0001", "ZN-0002", "ZN-0003", "ZN-0004"])  # nosec B311
        self.client.get(f"/api/zones/{zone_id}", name="/api/zones/[id]")

    @task(1)
    def zone_history(self):
        self.client.get("/api/zones/ZN-0001/history", name="/api/zones/[id]/history")


class Editor(_LoggedInUser):
    weight = 1
    wait_time = between(1, 3)
    username, password = "editor", "editor123"  # nosec B105 - demo account

    def on_start(self):
        super().on_start()
        # Each simulated editor works on its own zone, so memory stays bounded
        # during long endurance runs (it keeps editing the same draft).
        payload = {
            "name": f"Perf {uuid.uuid4().hex[:10]}",
            "type": "DANGER",
            "lower_ft": 0,
            "upper_ft": 3000,
            "coordinates": _square(50.5, 4.5),
        }
        zone = self.client.post("/api/zones", json=payload, name="/api/zones [create]").json()
        self.zone_id, self.revision, self.payload = zone["id"], zone["revision"], payload

    @task(3)
    def edit_draft(self):
        self.payload["upper_ft"] = random.randrange(1000, 20000, 100)  # nosec B311
        with self.client.put(
            f"/api/zones/{self.zone_id}/draft",
            json={**self.payload, "base_revision": self.revision},
            name="/api/zones/[id]/draft",
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                self.revision = response.json()["revision"]
            else:
                response.failure(f"draft update failed: {response.status_code}")

    @task(2)
    def list_zones(self):
        self.client.get("/api/zones", name="/api/zones")
