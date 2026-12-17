"""Zone management workflow through the UI, per role."""

import pytest
from playwright.sync_api import expect

from support.api_client import AirspaceApi
from support.factories import square, unique_name
from support.users import EDITOR

pytestmark = pytest.mark.ui


@pytest.mark.req("REQ-002")
def test_viewer_has_no_edit_controls_and_no_drafts(login_as):
    """A viewer sees only published zones and no create, edit or publish controls."""
    zones = login_as("viewer")

    assert "ZN-0005" not in zones.visible_zone_ids()  # draft-only zone
    expect(zones.new_zone_button).to_have_count(0)

    zones.select("ZN-0004")  # published zone with a pending draft
    expect(zones.detail_status).to_have_text("Published")
    expect(zones.field_row("upper_ft")).to_contain_text("5,000 ft")
    expect(zones.edit_button).to_have_count(0)
    expect(zones.publish_button).to_have_count(0)


@pytest.mark.smoke
@pytest.mark.req("REQ-003", "REQ-013")
def test_editor_creates_zone_as_draft(login_as):
    """An editor creates a zone; it appears as a draft in the list and dashed on the map."""
    zones = login_as("editor")
    name = unique_name("UI zone")

    zones.new_zone_button.click()
    zones.form.fill(name=name, type="DANGER", lower=1000, upper=4500, coordinates=square(50.6, 5.2))
    zones.form.submit()

    expect(zones.notice).to_contain_text("created as draft")
    row = zones.row_by_name(name)
    expect(row).to_contain_text("Draft")
    expect(row).to_contain_text("1,000 ft – 4,500 ft")
    zone_id = row.locator("td").first.inner_text()
    expect(zones.map_shape(zone_id, "draft")).to_have_count(1)
    expect(zones.map_shape(zone_id, "published")).to_have_count(0)


@pytest.mark.req("REQ-003", "REQ-010")
def test_editor_changes_published_zone_and_sees_differences(login_as):
    """Editing a published zone creates a draft; the detail view highlights what changed."""
    zones = login_as("editor")
    zones.select("ZN-0002")

    zones.edit_button.click()
    zones.form.fill(upper=3000)
    zones.form.submit()

    expect(zones.notice).to_have_text("Draft saved.")
    expect(zones.detail_status).to_have_text("Pending changes")
    expect(zones.field_row("upper_ft")).to_have_attribute("data-changed", "true")
    expect(zones.field_row("upper_ft")).to_contain_text("2,000 ft")  # published column
    expect(zones.field_row("upper_ft")).to_contain_text("3,000 ft")  # draft column
    expect(zones.field_row("name")).to_have_attribute("data-changed", "false")


@pytest.mark.req("REQ-004", "REQ-009", "REQ-012")
def test_approver_publishes_pending_draft(login_as):
    """An approver publishes a draft; the version goes up and the history shows who did it."""
    zones = login_as("approver")
    zones.select("ZN-0004")
    expect(zones.detail_version).to_have_text("Version 1")
    expect(zones.edit_button).to_have_count(0)  # approvers do not edit (four-eyes)

    zones.publish_button.click()

    expect(zones.notice).to_have_text("Zone ZN-0004 published as version 2.")
    expect(zones.detail_version).to_have_text("Version 2")
    expect(zones.detail_status).to_have_text("Published")
    expect(zones.history_entries).to_have_count(2)
    expect(zones.history_entries.first).to_contain_text("v2 published by approver")


@pytest.mark.req("REQ-003", "REQ-010")
def test_editor_discards_draft(login_as):
    """Discarding a draft returns the zone to its published state."""
    zones = login_as("editor")
    zones.select("ZN-0004")

    zones.discard_button.click()

    expect(zones.notice).to_have_text("Draft discarded.")
    expect(zones.detail_status).to_have_text("Published")
    expect(zones.discard_button).to_have_count(0)


@pytest.mark.req("REQ-006", "REQ-007")
@pytest.mark.parametrize(
    ("lower", "upper", "coordinates", "message"),
    [
        (5000, 3000, square(), "Lower limit must be below upper limit"),
        (0, 3000, square()[:-1], "Polygon must be closed"),
        (0, 70000, square(), "less than or equal to 66000"),
    ],
    ids=["inverted-limits", "open-polygon", "above-fl660"],
)
def test_invalid_input_shows_validation_message(login_as, lower, upper, coordinates, message):
    """Invalid zone data is refused and the server's reason is shown in the form."""
    zones = login_as("editor")
    zones.new_zone_button.click()

    zones.form.fill(name=unique_name(), lower=lower, upper=upper, coordinates=coordinates)
    zones.form.submit()

    expect(zones.form.error).to_contain_text(message)
    expect(zones.notice).to_have_count(0)


@pytest.mark.req("REQ-011")
def test_stale_edit_shows_conflict_and_keeps_other_users_change(login_as, server):
    """If someone else saved first, the user is told so and the other change is not overwritten."""
    zones = login_as("editor")
    zones.select("ZN-0003")
    zones.edit_button.click()

    # Meanwhile another editor changes the same zone through the API.
    other = AirspaceApi(server.url, EDITOR)
    other.change_ok("ZN-0003", upper_ft=4800)

    zones.form.fill(upper=4200)
    zones.form.submit()

    expect(zones.form.error).to_contain_text("changed by someone else")
    assert other.zone("ZN-0003")["draft"]["upper_ft"] == 4800
    other.close()


@pytest.mark.smoke
@pytest.mark.req("REQ-002", "REQ-003", "REQ-004", "REQ-010")
def test_end_to_end_three_users_at_the_same_time(login_as, new_user_page):
    """Editor creates, viewer cannot see it yet, approver publishes, viewer then sees it."""
    editor = login_as("editor")
    viewer = new_user_page("viewer")
    approver = new_user_page("approver")
    name = unique_name("E2E zone")

    editor.new_zone_button.click()
    editor.form.fill(name=name, type="RESTRICTED", lower=0, upper=2000, coordinates=square(51.0, 3.8))
    editor.form.submit()
    expect(editor.notice).to_contain_text("created as draft")

    viewer.refresh_button.click()
    expect(viewer.row_by_name(name)).to_have_count(0)

    approver.refresh_button.click()
    approver.row_by_name(name).click()
    approver.publish_button.click()
    expect(approver.notice).to_contain_text("published as version 1")

    viewer.refresh_button.click()
    expect(viewer.row_by_name(name)).to_contain_text("Published")
