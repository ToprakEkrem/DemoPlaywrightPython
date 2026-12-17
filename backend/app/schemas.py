"""Request/response schemas and data validation rules for airspace zones."""

from __future__ import annotations

import math
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_ALTITUDE_FT = 66_000  # FL660, upper limit of the managed airspace
MIN_POLYGON_POINTS = 4  # a closed triangle: 3 vertices + closing point
MAX_POLYGON_POINTS = 500


class ZoneType(StrEnum):
    CTR = "CTR"
    TMA = "TMA"
    RESTRICTED = "RESTRICTED"
    DANGER = "DANGER"
    PROHIBITED = "PROHIBITED"


class Role(StrEnum):
    VIEWER = "viewer"
    EDITOR = "editor"
    APPROVER = "approver"


class ZoneData(BaseModel):
    """The editable content of an airspace zone (REQ-006, REQ-007)."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=3, max_length=50)
    type: ZoneType
    lower_ft: int = Field(ge=0, le=MAX_ALTITUDE_FT, strict=True)
    upper_ft: int = Field(ge=0, le=MAX_ALTITUDE_FT, strict=True)
    coordinates: list[tuple[float, float]] = Field(min_length=MIN_POLYGON_POINTS, max_length=MAX_POLYGON_POINTS)

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 3:
            raise ValueError("Name must contain at least 3 non-blank characters")
        return value

    @field_validator("coordinates")
    @classmethod
    def valid_polygon(cls, coords: list[tuple[float, float]]) -> list[tuple[float, float]]:
        for index, (lat, lon) in enumerate(coords):
            if not (math.isfinite(lat) and -90 <= lat <= 90):
                raise ValueError(f"Point {index + 1}: latitude must be between -90 and 90")
            if not (math.isfinite(lon) and -180 <= lon <= 180):
                raise ValueError(f"Point {index + 1}: longitude must be between -180 and 180")
        if coords[0] != coords[-1]:
            raise ValueError("Polygon must be closed: the last point must equal the first point")
        if len(set(coords[:-1])) < 3:
            raise ValueError("Polygon must have at least 3 distinct points")
        return coords

    @model_validator(mode="after")
    def lower_below_upper(self) -> ZoneData:
        if self.lower_ft >= self.upper_ft:
            raise ValueError("Lower limit must be below upper limit")
        return self


class DraftUpdate(ZoneData):
    """A change to an existing zone. base_revision guards against lost updates (REQ-011)."""

    base_revision: int = Field(strict=True)


class RevisionRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    base_revision: int = Field(strict=True)


class LoginRequest(BaseModel):
    username: str = Field(max_length=100)
    password: str = Field(max_length=200)
