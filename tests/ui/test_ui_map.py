"""Map visualisation: what is drawn must match the data (UI vs API cross-check)."""

import pytest
from playwright.sync_api import expect

from support.api_client import AirspaceApi
from support.users import EDITOR, VIEWER

pytestmark = pytest.mark.ui


@pytest.mark.req("REQ-013")
@pytest.mark.parametrize(("role", "account"), [("viewer", VIEWER), ("editor", EDITOR)])
def test_map_draws_exactly_the_zones_from_the_api(login_as, server, role, account):
    """The map has one solid shape per published zone and (editors only) one dashed shape per draft."""
    api = AirspaceApi(server.url, account)
    zones_api = api.list_zones().json()
    api.close()
    published = {z["id"] for z in zones_api if z["published"]}
    drafts = {z["id"] for z in zones_api if z["draft"]}

    zones = login_as(role)

    expect(zones.map_shapes("published")).to_have_count(len(published))
    expect(zones.map_shapes("draft")).to_have_count(len(drafts))
    for zone_id in published:
        expect(zones.map_shape(zone_id, "published")).to_have_count(1)
    if role == "viewer":
        assert not drafts, "API leaked drafts to a viewer"


@pytest.mark.req("REQ-013")
def test_draft_shapes_are_dashed_and_published_are_solid(login_as):
    """Draft geometry is visually distinct: dashed outline, published geometry is solid."""
    zones = login_as("editor")

    expect(zones.map_shape("ZN-0005", "draft")).to_have_attribute("stroke-dasharray", "6 6")
    expect(zones.map_shape("ZN-0002", "published")).not_to_have_attribute("stroke-dasharray", "6 6")


@pytest.mark.req("REQ-013")
def test_type_filter_applies_to_list_and_map(login_as):
    """Filtering by type filters the list and the map together."""
    zones = login_as("viewer")

    zones.type_filter.select_option("CTR")

    expect(zones.rows).to_have_count(2)
    expect(zones.zone_count).to_have_text("2 zones")
    expect(zones.map_shapes("published")).to_have_count(2)
    for row in zones.rows.all():
        expect(row).to_contain_text("CTR")


@pytest.mark.req("REQ-013")
def test_clicking_a_shape_on_the_map_selects_the_zone(login_as):
    """Clicking a zone on the map opens its details."""
    zones = login_as("viewer")

    zones.map_shape("ZN-0002", "published").click()

    expect(zones.page.get_by_test_id("detail-name")).to_have_text("Antwerp CTR")
    expect(zones.row("ZN-0002")).to_have_attribute("aria-selected", "true")
