"""Login and role display in the browser."""

import pytest
from playwright.sync_api import Page, expect

from pages.login_page import LoginPage
from pages.zones_page import ZonesPage
from support.users import BY_ROLE

pytestmark = pytest.mark.ui


@pytest.mark.smoke
@pytest.mark.req("REQ-001")
@pytest.mark.parametrize("role", ["viewer", "editor", "approver"])
def test_user_logs_in_and_sees_name_and_role(page: Page, role):
    """A user logs in through the form and sees their name and role in the header."""
    account = BY_ROLE[role]

    LoginPage(page).open().login(account)

    zones = ZonesPage(page)
    expect(zones.current_user).to_have_text(account.display_name)
    expect(zones.current_role).to_have_text(role)


@pytest.mark.req("REQ-001")
def test_wrong_password_shows_generic_error(page: Page):
    """A wrong password shows a generic error and the user stays on the login form."""
    login = LoginPage(page).open()

    login.login_with("editor", "not-the-password")

    expect(login.error).to_have_text("Invalid username or password")
    expect(login.submit).to_be_visible()


@pytest.mark.req("REQ-001", "REQ-005")
def test_logout_returns_to_login_and_session_is_gone(page: Page, login_as):
    """After logging out, reloading the page does not restore the session."""
    zones = login_as("viewer")

    zones.logout_button.click()
    page.reload()

    expect(LoginPage(page).submit).to_be_visible()
    expect(zones.current_role).to_have_count(0)
