"""Airspace Zone Manager - demo system under test.

Run:  uvicorn app.main:app --reload   (from the backend folder)
"""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import auth
from .auth import User, current_token, current_user, require_role
from .schemas import DraftUpdate, LoginRequest, RevisionRef, Role, ZoneData, ZoneType
from .seed import seed
from .store import store

APP_ENV = os.getenv("APP_ENV", "dev")
STATIC_DIR = Path(os.getenv("STATIC_DIR", Path(__file__).resolve().parents[2] / "frontend" / "dist"))

app = FastAPI(title="Airspace Zone Manager", version="1.0.0")
seed(store)


@app.exception_handler(RequestValidationError)
def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Return 422 without echoing the submitted input.

    DEF-001: the default handler echoed the input back; NaN/Infinity values made that
    echo unserialisable and turned a 422 into a 500. Not echoing input also avoids
    reflecting hostile or oversized content back to the caller.
    """
    errors = [{"type": e["type"], "loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content={"detail": errors})


READ_ROLES = (Role.VIEWER, Role.EDITOR, Role.APPROVER)


def _sees_drafts(user: User) -> bool:
    return user.role in (Role.EDITOR, Role.APPROVER)


# ----- health & auth ----------------------------------------------------


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "version": app.version}


@app.post("/api/auth/login")
def login(body: LoginRequest) -> dict:
    token, user = auth.login(body.username, body.password)
    return {
        "token": token,
        "user": {"username": user.username, "display_name": user.display_name, "role": user.role},
    }


@app.post("/api/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(token: str = Depends(current_token)) -> Response:
    auth.logout(token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/api/me")
def me(user: User = Depends(current_user)) -> dict:
    return {"username": user.username, "display_name": user.display_name, "role": user.role}


# ----- zones --------------------------------------------------------------


@app.get("/api/zones")
def list_zones(type: ZoneType | None = None, user: User = Depends(current_user)) -> list[dict]:
    zones = store.list(include_drafts=_sees_drafts(user))
    if type is not None:
        zones = [z for z in zones if (z["draft"] or z["published"])["type"] == type.value]
    return zones


@app.get("/api/zones/{zone_id}")
def get_zone(zone_id: str, user: User = Depends(current_user)) -> dict:
    return store.get(zone_id, include_drafts=_sees_drafts(user))


@app.get("/api/zones/{zone_id}/history")
def get_history(zone_id: str, user: User = Depends(current_user)) -> list[dict]:
    return store.history(zone_id, include_drafts=_sees_drafts(user))


@app.post("/api/zones", status_code=status.HTTP_201_CREATED)
def create_zone(body: ZoneData, user: User = Depends(require_role(Role.EDITOR))) -> dict:
    return store.create(body, user)


@app.put("/api/zones/{zone_id}/draft")
def update_draft(zone_id: str, body: DraftUpdate, user: User = Depends(require_role(Role.EDITOR))) -> dict:
    return store.update_draft(zone_id, body, body.base_revision, user)


@app.post("/api/zones/{zone_id}/discard", response_model=None)
def discard_draft(zone_id: str, body: RevisionRef, user: User = Depends(require_role(Role.EDITOR))) -> Response | dict:
    result = store.discard_draft(zone_id, body.base_revision)
    if result is None:
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    return result


@app.post("/api/zones/{zone_id}/publish")
def publish(zone_id: str, body: RevisionRef, user: User = Depends(require_role(Role.APPROVER))) -> dict:
    return store.publish(zone_id, body.base_revision, user)


# ----- test support -------------------------------------------------------


@app.post("/api/test/reset", status_code=status.HTTP_204_NO_CONTENT)
def reset() -> Response:
    """Restore the seed data. Only available when APP_ENV=test."""
    if APP_ENV != "test":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not Found")
    seed(store)
    auth.reset_sessions()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ----- frontend (built React app) ------------------------------------------

if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")
