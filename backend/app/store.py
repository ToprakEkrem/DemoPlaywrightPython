"""In-memory zone store with a draft -> publish workflow and version history.

Rules implemented here:
* A zone is created as a draft. Drafts are never visible to viewers (REQ-002, REQ-010).
* Changing a published zone creates or updates a draft; the published
  version stays unchanged until an approver publishes the draft (REQ-010).
* Publishing creates the next version number; earlier versions are kept,
  read-only, in the history with who/when (REQ-009, REQ-012).
* Every write must name the revision it was based on; stale writes get
  409 Conflict so no change is silently lost (REQ-011).
* Zone names are unique, case-insensitive (REQ-008).
"""

from __future__ import annotations

import copy
import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime

from fastapi import HTTPException, status

from .auth import User
from .schemas import ZoneData


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class Zone:
    id: str
    revision: int = 1
    version: int = 0  # last published version, 0 = never published
    published: dict | None = None
    draft: dict | None = None
    history: list[dict] = field(default_factory=list)

    @property
    def status(self) -> str:
        if self.published is None:
            return "DRAFT"
        return "PENDING_CHANGES" if self.draft else "PUBLISHED"


class ZoneStore:
    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._zones: dict[str, Zone] = {}
        self._next_id = 1

    # ----- queries -------------------------------------------------------

    def list(self, include_drafts: bool) -> list[dict]:
        with self._lock:
            zones = [z for z in self._zones.values() if include_drafts or z.published]
            return [self._view(z, include_drafts) for z in zones]

    def get(self, zone_id: str, include_drafts: bool) -> dict:
        with self._lock:
            return self._view(self._find(zone_id, include_drafts), include_drafts)

    def history(self, zone_id: str, include_drafts: bool) -> list[dict]:
        with self._lock:
            zone = self._find(zone_id, include_drafts)
            return copy.deepcopy(zone.history)

    # ----- commands ------------------------------------------------------

    def create(self, data: ZoneData, user: User) -> dict:
        with self._lock:
            self._check_unique_name(data.name, exclude_id=None)
            zone_id = f"ZN-{self._next_id:04d}"
            self._next_id += 1
            zone = Zone(id=zone_id, draft=self._draft_payload(data, user))
            self._zones[zone_id] = zone
            return self._view(zone, include_drafts=True)

    def update_draft(self, zone_id: str, data: ZoneData, base_revision: int, user: User) -> dict:
        with self._lock:
            zone = self._find(zone_id, include_drafts=True)
            self._check_revision(zone, base_revision)
            self._check_unique_name(data.name, exclude_id=zone_id)
            zone.draft = self._draft_payload(data, user)
            zone.revision += 1
            return self._view(zone, include_drafts=True)

    def discard_draft(self, zone_id: str, base_revision: int) -> dict | None:
        with self._lock:
            zone = self._find(zone_id, include_drafts=True)
            self._check_revision(zone, base_revision)
            if zone.draft is None:
                raise HTTPException(status.HTTP_409_CONFLICT, "Zone has no draft to discard")
            if zone.published is None:
                # Never published: discarding the draft removes the zone entirely.
                del self._zones[zone_id]
                return None
            zone.draft = None
            zone.revision += 1
            return self._view(zone, include_drafts=True)

    def publish(self, zone_id: str, base_revision: int, user: User) -> dict:
        with self._lock:
            zone = self._find(zone_id, include_drafts=True)
            self._check_revision(zone, base_revision)
            if zone.draft is None:
                raise HTTPException(status.HTTP_409_CONFLICT, "Zone has no draft to publish")
            data = {k: v for k, v in zone.draft.items() if k not in ("updated_by", "updated_at")}
            zone.version += 1
            zone.published = {
                **data,
                "published_by": user.username,
                "published_at": _now(),
            }
            zone.history.append(
                {
                    "version": zone.version,
                    "data": copy.deepcopy(data),
                    "edited_by": zone.draft["updated_by"],
                    "published_by": user.username,
                    "published_at": zone.published["published_at"],
                }
            )
            zone.draft = None
            zone.revision += 1
            return self._view(zone, include_drafts=True)

    # ----- seeding -------------------------------------------------------

    def load(self, zones: list[Zone]) -> None:
        with self._lock:
            self._zones = {z.id: z for z in zones}
            self._next_id = len(zones) + 1

    # ----- helpers -------------------------------------------------------

    def _find(self, zone_id: str, include_drafts: bool) -> Zone:
        zone = self._zones.get(zone_id)
        if zone is None or (not include_drafts and zone.published is None):
            raise HTTPException(status.HTTP_404_NOT_FOUND, f"Zone {zone_id} not found")
        return zone

    @staticmethod
    def _check_revision(zone: Zone, base_revision: int) -> None:
        if base_revision != zone.revision:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                f"Zone {zone.id} was changed by someone else "
                f"(your revision {base_revision}, current revision {zone.revision}). "
                "Reload the zone and try again.",
            )

    def _check_unique_name(self, name: str, exclude_id: str | None) -> None:
        wanted = name.casefold()
        for zone in self._zones.values():
            if zone.id == exclude_id:
                continue
            names = {d["name"].casefold() for d in (zone.published, zone.draft) if d}
            if wanted in names:
                raise HTTPException(status.HTTP_409_CONFLICT, f"A zone named '{name}' already exists ({zone.id})")

    @staticmethod
    def _draft_payload(data: ZoneData, user: User) -> dict:
        payload = data.model_dump(mode="json", include=set(ZoneData.model_fields))
        payload["coordinates"] = [list(p) for p in payload["coordinates"]]
        return {**payload, "updated_by": user.username, "updated_at": _now()}

    @staticmethod
    def _view(zone: Zone, include_drafts: bool) -> dict:
        return {
            "id": zone.id,
            "revision": zone.revision,
            "version": zone.version,
            "status": zone.status if include_drafts else "PUBLISHED",
            "published": copy.deepcopy(zone.published),
            "draft": copy.deepcopy(zone.draft) if include_drafts else None,
        }


store = ZoneStore()
