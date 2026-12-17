"""Demo data. Shapes and limits are approximate and fictional: NOT for operational use."""

from __future__ import annotations

from .store import Zone, ZoneStore

T0 = "2026-10-01T08:00:00+00:00"
T1 = "2026-11-15T09:30:00+00:00"
T2 = "2026-12-10T14:05:00+00:00"


def _box(north: float, west: float, south: float, east: float) -> list[list[float]]:
    return [[north, west], [north, east], [south, east], [south, west], [north, west]]


def _published(zone_id: str, versions: list[dict], draft: dict | None = None) -> Zone:
    history = []
    for number, data in enumerate(versions, start=1):
        history.append(
            {
                "version": number,
                "data": data,
                "edited_by": "editor",
                "published_by": "approver",
                "published_at": T0 if number == 1 else T1,
            }
        )
    last = history[-1]
    return Zone(
        id=zone_id,
        revision=len(versions) * 2 + (1 if draft else 0),
        version=len(versions),
        published={**last["data"], "published_by": "approver", "published_at": last["published_at"]},
        draft=draft,
        history=history,
    )


def seed(store: ZoneStore) -> None:
    brussels_ctr_v1 = {
        "name": "Brussels CTR",
        "type": "CTR",
        "lower_ft": 0,
        "upper_ft": 2000,
        "coordinates": _box(50.98, 4.30, 50.80, 4.70),
    }
    brussels_ctr_v2 = {**brussels_ctr_v1, "upper_ft": 2500}

    restricted = {
        "name": "EBR-26 Beauvechain",
        "type": "RESTRICTED",
        "lower_ft": 0,
        "upper_ft": 5000,
        "coordinates": _box(50.82, 4.70, 50.70, 4.85),
    }

    zones = [
        _published("ZN-0001", [brussels_ctr_v1, brussels_ctr_v2]),
        _published(
            "ZN-0002",
            [
                {
                    "name": "Antwerp CTR",
                    "type": "CTR",
                    "lower_ft": 0,
                    "upper_ft": 2000,
                    "coordinates": _box(51.27, 4.33, 51.12, 4.60),
                }
            ],
        ),
        _published(
            "ZN-0003",
            [
                {
                    "name": "Brussels TMA 1",
                    "type": "TMA",
                    "lower_ft": 2500,
                    "upper_ft": 4500,
                    "coordinates": _box(51.10, 4.05, 50.65, 4.95),
                }
            ],
        ),
        _published(
            "ZN-0004",
            [restricted],
            draft={
                **restricted,
                "upper_ft": 6500,
                "updated_by": "editor",
                "updated_at": T2,
            },
        ),
        Zone(
            id="ZN-0005",
            revision=1,
            draft={
                "name": "EBD-30 Training Area",
                "type": "DANGER",
                "lower_ft": 1000,
                "upper_ft": 9500,
                "coordinates": [[50.45, 5.05], [50.45, 5.45], [50.20, 5.45], [50.20, 5.20], [50.45, 5.05]],
                "updated_by": "editor",
                "updated_at": T2,
            },
        ),
    ]
    store.load(zones)
