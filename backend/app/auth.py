"""Very small token authentication with role-based access control (REQ-001..REQ-005).

Demo only: users and passwords are fixed test accounts, tokens live in memory.
"""

from __future__ import annotations

import hmac
import secrets
import threading
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status

from .schemas import Role


@dataclass(frozen=True)
class User:
    username: str
    display_name: str
    role: Role


# Demo accounts. Not real credentials.
_USERS: dict[str, tuple[str, User]] = {
    "viewer": ("viewer123", User("viewer", "Vera Viewer", Role.VIEWER)),
    "editor": ("editor123", User("editor", "Eddie Editor", Role.EDITOR)),
    "editor2": ("editor234", User("editor2", "Elena Editor", Role.EDITOR)),
    "approver": ("approver123", User("approver", "Alex Approver", Role.APPROVER)),
}

_tokens: dict[str, User] = {}
_lock = threading.Lock()

INVALID_LOGIN = "Invalid username or password"


def login(username: str, password: str) -> tuple[str, User]:
    entry = _USERS.get(username)
    # Compare even when the user does not exist, so both failures look the same.
    expected = entry[0] if entry else "x" * 16
    if not hmac.compare_digest(expected.encode(), password.encode()) or entry is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, INVALID_LOGIN)
    token = secrets.token_urlsafe(24)
    with _lock:
        _tokens[token] = entry[1]
    return token, entry[1]


def logout(token: str) -> None:
    with _lock:
        _tokens.pop(token, None)


def reset_sessions() -> None:
    with _lock:
        _tokens.clear()


def _token_from_header(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return authorization.removeprefix("Bearer ").strip()


def current_user(token: str = Depends(_token_from_header)) -> User:
    with _lock:
        user = _tokens.get(token)
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Session expired or invalid",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def current_token(token: str = Depends(_token_from_header)) -> str:
    return token


def require_role(*roles: Role):
    def dependency(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Role '{user.role.value}' is not allowed to perform this action",
            )
        return user

    return dependency
