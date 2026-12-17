"""Demo test accounts of the system under test (see backend/app/auth.py)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Account:
    username: str
    password: str
    display_name: str
    role: str


VIEWER = Account("viewer", "viewer123", "Vera Viewer", "viewer")
EDITOR = Account("editor", "editor123", "Eddie Editor", "editor")
EDITOR_2 = Account("editor2", "editor234", "Elena Editor", "editor")
APPROVER = Account("approver", "approver123", "Alex Approver", "approver")

BY_ROLE = {"viewer": VIEWER, "editor": EDITOR, "approver": APPROVER}
