"""Page object for the main screen: zone list, map, detail panel and editor form."""

from __future__ import annotations

from playwright.sync_api import Locator, Page, expect


class ZoneForm:
    def __init__(self, page: Page):
        self.root = page.locator("form.zone-form")
        self.name = self.root.get_by_label("Name")
        self.type = self.root.get_by_label("Type")
        self.lower = self.root.get_by_label("Lower limit (ft)")
        self.upper = self.root.get_by_label("Upper limit (ft)")
        self.coordinates = self.root.get_by_label("Coordinates")
        self.error = page.get_by_test_id("form-error")

    def fill(
        self,
        name: str | None = None,
        type: str | None = None,
        lower: int | None = None,
        upper: int | None = None,
        coordinates: list[list[float]] | None = None,
    ) -> ZoneForm:
        if name is not None:
            self.name.fill(name)
        if type is not None:
            self.type.select_option(type)
        if lower is not None:
            self.lower.fill(str(lower))
        if upper is not None:
            self.upper.fill(str(upper))
        if coordinates is not None:
            self.coordinates.fill("\n".join(f"{lat}, {lon}" for lat, lon in coordinates))
        return self

    def submit(self) -> None:
        self.root.locator("button[type=submit]").click()


class ZonesPage:
    def __init__(self, page: Page):
        self.page = page
        self.current_user = page.get_by_test_id("current-user")
        self.current_role = page.get_by_test_id("current-role")
        self.logout_button = page.get_by_role("button", name="Log out")
        self.type_filter = page.locator(".toolbar").get_by_label("Type")
        self.refresh_button = page.get_by_role("button", name="Refresh")
        self.new_zone_button = page.get_by_role("button", name="New zone")
        self.zone_count = page.get_by_test_id("zone-count")
        self.rows = page.get_by_test_id("zone-table").locator("tbody tr")
        self.notice = page.get_by_test_id("notice")
        self.banner = page.get_by_test_id("status-banner")
        self.retry_button = page.get_by_test_id("retry-button")
        self.map = page.get_by_test_id("zone-map")
        self.form = ZoneForm(page)
        # detail panel
        self.detail = page.get_by_test_id("zone-detail")
        self.detail_status = page.get_by_test_id("detail-status")
        self.detail_version = page.get_by_test_id("detail-version")
        self.history_entries = page.get_by_test_id("history-entry")
        self.action_error = page.get_by_test_id("action-error")
        self.edit_button = self.detail.get_by_role("button", name="Edit")
        self.publish_button = self.detail.get_by_role("button", name="Publish")
        self.discard_button = self.detail.get_by_role("button", name="Discard draft")

    # ----- list -----
    def row(self, zone_id: str) -> Locator:
        return self.page.get_by_test_id(f"zone-row-{zone_id}")

    def row_by_name(self, name: str) -> Locator:
        return self.rows.filter(has=self.page.locator("td.name", has_text=name))

    def select(self, zone_id: str) -> None:
        self.row(zone_id).click()
        expect(self.detail).to_be_visible()

    def wait_loaded(self) -> ZonesPage:
        expect(self.current_role).to_be_visible()
        expect(self.rows.first).to_be_visible()
        return self

    def visible_zone_ids(self) -> list[str]:
        return [r.removeprefix("zone-row-") for r in self.rows.evaluate_all("rs => rs.map(r => r.dataset.testid)")]

    # ----- map -----
    def map_shapes(self, kind: str) -> Locator:
        """kind: 'published' or 'draft'."""
        return self.map.locator(f"path.zone-{kind}")

    def map_shape(self, zone_id: str, kind: str) -> Locator:
        return self.map.locator(f"path.zone-{kind}.zone-shape-{zone_id}")

    # ----- detail -----
    def field_row(self, field: str) -> Locator:
        return self.page.get_by_test_id(f"field-{field}")
