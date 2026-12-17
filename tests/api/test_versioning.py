"""Versioning workflow: drafts, publication, history, audit trail and lost-update protection."""

import pytest

from support.factories import editable

pytestmark = pytest.mark.api


@pytest.mark.smoke
@pytest.mark.req("REQ-003", "REQ-004", "REQ-009", "REQ-012")
def test_full_lifecycle_create_publish_change_publish(editor, approver, viewer):
    """A new zone goes draft -> v1 -> pending change -> v2, with full history."""
    created = editor.create_ok(name="Lifecycle zone", upper_ft=3000)
    zone_id = created["id"]
    assert (created["status"], created["version"]) == ("DRAFT", 0)

    v1 = approver.publish_ok(zone_id)
    assert (v1["status"], v1["version"]) == ("PUBLISHED", 1)

    pending = editor.change_ok(zone_id, upper_ft=4000)
    assert pending["status"] == "PENDING_CHANGES"

    v2 = approver.publish_ok(zone_id)
    assert (v2["status"], v2["version"]) == ("PUBLISHED", 2)
    assert v2["published"]["upper_ft"] == 4000

    history = viewer.history(zone_id).json()
    assert [h["version"] for h in history] == [1, 2]
    assert [h["data"]["upper_ft"] for h in history] == [3000, 4000]


@pytest.mark.req("REQ-009")
def test_earlier_versions_stay_unchanged(editor, approver):
    """Publishing a new version does not alter the stored data of earlier versions."""
    before = approver.history("ZN-0001").json()

    editor.change_ok("ZN-0001", name="Brussels CTR (renamed)", lower_ft=500)
    approver.publish_ok("ZN-0001")

    after = approver.history("ZN-0001").json()
    assert after[: len(before)] == before
    assert after[-1]["version"] == before[-1]["version"] + 1


@pytest.mark.req("REQ-012")
def test_audit_trail_records_editor_publisher_and_time(editor, approver):
    """Each history entry records who edited, who published and when."""
    editor.change_ok("ZN-0002", upper_ft=2200)

    approver.publish_ok("ZN-0002")

    entry = approver.history("ZN-0002").json()[-1]
    assert entry["edited_by"] == "editor"
    assert entry["published_by"] == "approver"
    assert entry["published_at"].endswith("+00:00"), "timestamps must be UTC"


@pytest.mark.req("REQ-010")
def test_change_does_not_alter_published_version(editor):
    """Editing a published zone creates a draft; the published data stays as it was."""
    original = editor.zone("ZN-0002")["published"]

    changed = editor.change_ok("ZN-0002", upper_ft=2400)

    assert changed["published"] == original
    assert changed["draft"]["upper_ft"] == 2400
    assert changed["version"] == 1


@pytest.mark.req("REQ-010")
def test_discard_restores_published_state(editor):
    """Discarding a draft brings the zone back to exactly its published state."""
    zone = editor.zone("ZN-0004")
    assert zone["status"] == "PENDING_CHANGES"

    response = editor.discard("ZN-0004", zone["revision"])

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "PUBLISHED"
    assert body["draft"] is None
    assert body["published"] == zone["published"]


@pytest.mark.req("REQ-010")
def test_discarding_never_published_zone_removes_it(editor, approver):
    """A zone that was never published disappears when its only draft is discarded."""
    zone = editor.zone("ZN-0005")

    assert editor.discard("ZN-0005", zone["revision"]).status_code == 204

    assert approver.get_zone("ZN-0005").status_code == 404


@pytest.mark.req("REQ-009")
def test_publish_without_draft_is_refused(approver):
    """Publishing a zone that has no pending draft gives 409 and changes nothing."""
    zone = approver.zone("ZN-0002")

    response = approver.publish("ZN-0002", zone["revision"])

    assert response.status_code == 409
    assert approver.zone("ZN-0002") == zone


# ----- lost update protection (REQ-011) ----------------------------------------


@pytest.mark.smoke
@pytest.mark.req("REQ-011")
def test_concurrent_edit_second_writer_gets_conflict(editor, editor2):
    """Two editors edit the same revision: the first wins, the second gets 409, nothing is lost."""
    zone = editor.zone("ZN-0003")
    base = editable(zone)

    first = editor.update_draft("ZN-0003", {**base, "upper_ft": 5000}, zone["revision"])
    second = editor2.update_draft("ZN-0003", {**base, "upper_ft": 5500}, zone["revision"])

    assert first.status_code == 200
    assert second.status_code == 409
    assert "changed by someone else" in second.json()["detail"]
    assert editor.zone("ZN-0003")["draft"]["upper_ft"] == 5000


@pytest.mark.req("REQ-011")
def test_approver_cannot_publish_draft_changed_after_review(editor, approver):
    """If the draft changes after the approver loaded it, publishing that stale revision fails."""
    reviewed = approver.zone("ZN-0004")
    editor.change_ok("ZN-0004", upper_ft=9000)  # change after the review

    response = approver.publish("ZN-0004", reviewed["revision"])

    assert response.status_code == 409
    assert approver.zone("ZN-0004")["version"] == reviewed["version"], "stale draft was published"


@pytest.mark.req("REQ-011")
@pytest.mark.parametrize("offset", [-1, 1, 100])
def test_wrong_base_revision_rejected(editor, offset):
    """Any base revision other than the current one is refused."""
    zone = editor.zone("ZN-0001")

    response = editor.update_draft("ZN-0001", editable(zone), zone["revision"] + offset)

    assert response.status_code == 409
    assert editor.zone("ZN-0001") == zone
