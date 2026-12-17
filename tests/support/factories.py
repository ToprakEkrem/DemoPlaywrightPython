"""Test data builders: valid by default, override only what a test is about."""

from __future__ import annotations

import uuid


def unique_name(prefix: str = "Test zone") -> str:
    return f"{prefix} {uuid.uuid4().hex[:8]}"


def square(lat: float = 50.5, lon: float = 4.5, size: float = 0.1) -> list[list[float]]:
    return [
        [lat, lon],
        [lat, lon + size],
        [lat - size, lon + size],
        [lat - size, lon],
        [lat, lon],
    ]


def zone_payload(**overrides) -> dict:
    data = {
        "name": unique_name(),
        "type": "RESTRICTED",
        "lower_ft": 0,
        "upper_ft": 3000,
        "coordinates": square(),
    }
    data.update(overrides)
    return data


def editable(zone: dict) -> dict:
    """The editable fields of a zone response (draft if present, else published)."""
    source = zone["draft"] or zone["published"]
    return {k: source[k] for k in ("name", "type", "lower_ft", "upper_ft", "coordinates")}
