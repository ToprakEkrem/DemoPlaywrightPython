"""Data integrity: validation of zone data at the API boundary.

Boundary values come from REQ-006 / REQ-007: 0 and 66000 ft, 4 and 500 points,
latitude +-90, longitude +-180.
"""

import pytest

from support.factories import square, zone_payload

pytestmark = pytest.mark.api


def _error_text(response) -> str:
    return " ".join(str(e["msg"]) for e in response.json()["detail"])


# ----- vertical limits (REQ-006) -------------------------------------------------


@pytest.mark.req("REQ-006")
@pytest.mark.parametrize(
    ("lower", "upper"),
    [(0, 1), (0, 66000), (65999, 66000), (2500, 4500)],
    ids=["sfc-to-1ft", "sfc-to-fl660", "1ft-band-at-top", "typical"],
)
def test_valid_vertical_limits_accepted(editor, lower, upper):
    """Vertical limits on and inside the boundaries are accepted."""
    response = editor.create(zone_payload(lower_ft=lower, upper_ft=upper))

    assert response.status_code == 201, response.text
    assert response.json()["draft"]["lower_ft"] == lower
    assert response.json()["draft"]["upper_ft"] == upper


@pytest.mark.req("REQ-006")
@pytest.mark.parametrize(
    ("lower", "upper", "expected_message"),
    [
        (3000, 3000, "Lower limit must be below upper limit"),
        (5000, 3000, "Lower limit must be below upper limit"),
        (-1, 3000, "greater than or equal to 0"),
        (0, 66001, "less than or equal to 66000"),
        (0, 3000.5, "valid integer"),
        ("0", 3000, "valid integer"),
        (None, 3000, "valid integer"),
        (True, 3000, "valid integer"),
    ],
    ids=["equal", "inverted", "below-sfc", "above-fl660", "decimal", "string", "null", "boolean"],
)
def test_invalid_vertical_limits_rejected(editor, lower, upper, expected_message):
    """Invalid vertical limits are rejected with 422 and a clear message."""
    response = editor.create(zone_payload(lower_ft=lower, upper_ft=upper))

    assert response.status_code == 422
    assert expected_message in _error_text(response)


# ----- geometry (REQ-007) --------------------------------------------------------


@pytest.mark.req("REQ-007")
@pytest.mark.parametrize(
    "coordinates",
    [
        [[50.0, 4.0], [50.0, 4.1], [49.9, 4.0], [50.0, 4.0]],
        square(),
        [[90, 180], [90, -180], [-90, -180], [90, 180]],
        [[50 + i * 0.001, 4.0 + (i % 2) * 0.001] for i in range(499)] + [[50.0, 4.0]],
    ],
    ids=["triangle-min-4-points", "square", "extreme-coordinates", "max-500-points"],
)
def test_valid_geometry_accepted(editor, coordinates):
    """Closed polygons inside the limits are accepted unchanged."""
    response = editor.create(zone_payload(coordinates=coordinates))

    assert response.status_code == 201, response.text
    assert response.json()["draft"]["coordinates"] == [[float(a), float(b)] for a, b in coordinates]


@pytest.mark.req("REQ-007")
@pytest.mark.parametrize(
    ("coordinates", "expected_message"),
    [
        (square()[:-1], "must be closed"),
        ([[50.0, 4.0], [50.0, 4.1], [50.0, 4.0]], "at least 4"),
        ([[50.0, 4.0], [50.0, 4.1], [50.0, 4.1], [50.0, 4.0]], "at least 3 distinct"),
        ([[91, 4.0], [50.0, 4.1], [49.9, 4.0], [91, 4.0]], "latitude"),
        ([[50.0, 181], [50.0, 4.1], [49.9, 4.0], [50.0, 181]], "longitude"),
        ([[50 + i * 0.001, 4.0] for i in range(500)] + [[50.0, 4.0]], "at most 500"),
        ([[50.0], [50.0, 4.1], [49.9, 4.0], [50.0]], "Field required"),
        ([], "at least 4"),
    ],
    ids=["open-polygon", "too-few-points", "collinear-duplicates", "lat-out-of-range",
         "lon-out-of-range", "501-points", "point-missing-lon", "empty"],
)  # fmt: skip
def test_invalid_geometry_rejected(editor, coordinates, expected_message):
    """Invalid polygons are rejected with 422 and a clear message."""
    response = editor.create(zone_payload(coordinates=coordinates))

    assert response.status_code == 422
    assert expected_message in _error_text(response)


# ----- names (REQ-008) ------------------------------------------------------------


@pytest.mark.req("REQ-008")
@pytest.mark.parametrize("name", ["Brussels CTR", "brussels ctr", "BRUSSELS CTR", "EBD-30 Training Area"])
def test_duplicate_names_rejected_case_insensitive(editor, name):
    """A name already used by a published zone or a draft is refused with 409."""
    response = editor.create(zone_payload(name=name))

    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]


@pytest.mark.req("REQ-008")
def test_renaming_to_existing_name_rejected(editor):
    """Renaming a zone to another zone's name is refused; keeping its own name is fine."""
    zone = editor.zone("ZN-0002")
    data = {**zone["published"]}
    data = {k: data[k] for k in ("name", "type", "lower_ft", "upper_ft", "coordinates")}

    clash = editor.update_draft("ZN-0002", {**data, "name": "Brussels TMA 1"}, zone["revision"])
    same = editor.update_draft("ZN-0002", {**data, "upper_ft": 2100}, zone["revision"])

    assert clash.status_code == 409
    assert same.status_code == 200, same.text


@pytest.mark.req("REQ-008")
@pytest.mark.parametrize("name", ["ab", "   ab   ", "x" * 51], ids=["too-short", "blank-padded", "too-long"])
def test_invalid_names_rejected(editor, name):
    """Names must have 3 to 50 non-blank characters."""
    assert editor.create(zone_payload(name=name)).status_code == 422
