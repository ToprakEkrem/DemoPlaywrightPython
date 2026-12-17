"""Degraded modes: backend down, failing or slow (REQ-014, REQ-015).

Faults are injected with Playwright network interception (page.route), so no change
to the backend or the environment is needed and the tests are deterministic.
"""

import re

import pytest
from playwright.sync_api import Page, expect

from pages.zones_page import ZonesPage

pytestmark = pytest.mark.ui

ZONES_API = re.compile(r"/api/zones(\?.*)?$")


def _go_down(page: Page, how: str) -> None:
    if how == "network-down":
        page.route(ZONES_API, lambda route: route.abort("connectionrefused"))
    elif how == "server-error-503":
        page.route(ZONES_API, lambda route: route.fulfill(status=503, body="Service Unavailable"))
    elif how == "server-error-500-html":
        page.route(ZONES_API, lambda route: route.fulfill(status=500, body="<html>Proxy error</html>"))


@pytest.mark.smoke
@pytest.mark.req("REQ-014")
@pytest.mark.parametrize("how", ["network-down", "server-error-503", "server-error-500-html"])
def test_outage_keeps_last_known_data_read_only(login_as, page: Page, how):
    """During an outage the last known data stays visible, a warning is shown and editing is disabled."""
    zones = login_as("editor")
    ids_before = zones.visible_zone_ids()

    _go_down(page, how)
    zones.refresh_button.click()

    expect(zones.banner).to_be_visible()
    expect(zones.banner).to_contain_text("Showing last known data from")
    expect(zones.banner).to_contain_text("Editing is disabled")
    assert zones.visible_zone_ids() == ids_before, "last known data was lost"
    expect(zones.map_shapes("published")).to_have_count(4)
    expect(zones.new_zone_button).to_be_disabled()
    zones.select("ZN-0004")
    expect(zones.edit_button).to_be_disabled()


@pytest.mark.req("REQ-014")
def test_recovers_after_backend_comes_back(login_as, page: Page):
    """When the backend is back, Retry clears the warning and enables editing again."""
    zones = login_as("editor")
    _go_down(page, "network-down")
    zones.refresh_button.click()
    expect(zones.banner).to_be_visible()

    page.unroute(ZONES_API)
    zones.retry_button.click()

    expect(zones.banner).to_have_count(0)
    expect(zones.new_zone_button).to_be_enabled()


@pytest.mark.req("REQ-014")
def test_outage_at_startup_shows_warning_instead_of_blank_page(login_as, page: Page):
    """If the backend is down when the page loads, the user gets a clear warning, not a blank page."""
    login_as("viewer")
    _go_down(page, "network-down")

    page.reload()

    zones = ZonesPage(page)
    expect(zones.banner).to_contain_text("Cannot reach the server.")
    expect(zones.banner).to_contain_text("No data could be loaded.")


@pytest.mark.req("REQ-015")
def test_slow_backend_times_out_with_message(login_as, page: Page):
    """When the backend does not answer within 3 s, the UI stops waiting and says so."""
    zones = login_as("viewer")
    page.route(ZONES_API, lambda route: None)  # request hangs: never answered

    zones.refresh_button.click()

    expect(zones.banner).to_contain_text("taking too long", timeout=6_000)
    expect(zones.banner).to_have_attribute("data-kind", "timeout")
    expect(zones.rows).to_have_count(4)
