"""UI fixtures: fresh data per test, no external map tiles, logged-in pages per role."""

import re

import pytest
from playwright.sync_api import BrowserContext, Page, expect

from pages.login_page import LoginPage
from pages.zones_page import ZonesPage
from support.users import BY_ROLE

# Map tiles come from openstreetmap.org. Tests must not depend on an external
# service, so tile requests are answered locally with an empty response.
TILE_SERVER = re.compile(r"tile\.openstreetmap\.org")

expect.set_options(timeout=7_000)


@pytest.fixture(autouse=True)
def _ui_isolation(reset_data):
    """Every UI test starts from the seed data."""


@pytest.fixture
def context(context: BrowserContext) -> BrowserContext:
    context.route(TILE_SERVER, lambda route: route.fulfill(status=204))
    return context


@pytest.fixture
def login_as(page: Page):
    """Log in through the real login form and return the main page object."""

    def _login(role: str) -> ZonesPage:
        LoginPage(page).open().login(BY_ROLE[role])
        return ZonesPage(page).wait_loaded()

    return _login


@pytest.fixture
def new_user_page(browser, base_url):
    """A second, independent browser session (other user, same time)."""
    contexts = []

    def _open(role: str) -> ZonesPage:
        ctx = browser.new_context(base_url=base_url)
        ctx.route(TILE_SERVER, lambda route: route.fulfill(status=204))
        contexts.append(ctx)
        page = ctx.new_page()
        LoginPage(page).open().login(BY_ROLE[role])
        return ZonesPage(page).wait_loaded()

    yield _open
    for ctx in contexts:
        ctx.close()
