"""Shared fixtures and the traceability plugin.

* `server`   starts the system under test (FastAPI + built React app) on a free port,
             unless BASE_URL points at an already deployed environment.
* `base_url` is used by pytest-playwright for page.goto("/").
* Every test must carry @pytest.mark.req("REQ-xxx"); the catalog of tests and the
  outcome of each run are written to reports/trace/ for tools/traceability.py.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import allure
import httpx
import pytest
import yaml

from support.api_client import AirspaceApi
from support.users import APPROVER, EDITOR, EDITOR_2, VIEWER

ROOT = Path(__file__).resolve().parents[1]
TRACE_DIR = ROOT / "reports" / "trace"


# ----- system under test ----------------------------------------------------


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_until_healthy(url: str, timeout: float = 30) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            if httpx.get(f"{url}/api/health", timeout=1).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.2)
    raise RuntimeError(f"System under test did not become healthy at {url}")


class Server:
    def __init__(self, url: str, process: subprocess.Popen | None):
        self.url = url
        self.process = process

    @property
    def pid(self) -> int | None:
        return self.process.pid if self.process else None


@pytest.fixture(scope="session")
def server():
    external = os.getenv("BASE_URL")
    if external:
        _wait_until_healthy(external.rstrip("/"))
        yield Server(external.rstrip("/"), None)
        return

    if not (ROOT / "frontend" / "dist" / "index.html").exists():
        pytest.exit("frontend/dist is missing: run 'npm run build' in frontend/ first", returncode=2)

    port = _free_port()
    log = open(ROOT / "reports" / "server.log", "w", encoding="utf-8")  # noqa: SIM115
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=ROOT / "backend",
        env={**os.environ, "APP_ENV": "test"},
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    url = f"http://127.0.0.1:{port}"
    try:
        _wait_until_healthy(url)
        yield Server(url, process)
    finally:
        process.terminate()
        process.wait(timeout=10)
        log.close()


@pytest.fixture(scope="session")
def base_url(server) -> str:
    return server.url


@pytest.fixture
def reset_data(server):
    """Restore the seed data so every test starts from the same known state."""
    response = httpx.post(f"{server.url}/api/test/reset")
    assert response.status_code == 204, "Test reset endpoint unavailable (is APP_ENV=test?)"


# ----- API clients per role ---------------------------------------------------


@pytest.fixture
def anonymous(server, reset_data):
    client = AirspaceApi(server.url)
    yield client
    client.close()


def _client_fixture(account):
    @pytest.fixture
    def fixture(server, reset_data):
        client = AirspaceApi(server.url, account)
        yield client
        client.close()

    return fixture


viewer = _client_fixture(VIEWER)
editor = _client_fixture(EDITOR)
editor2 = _client_fixture(EDITOR_2)
approver = _client_fixture(APPROVER)


# ----- Allure report labels ----------------------------------------------------------

REQUIREMENTS = {
    r["id"]: r
    for r in yaml.safe_load((ROOT / "requirements" / "system-requirements.yaml").read_text(encoding="utf-8"))[
        "requirements"
    ]
}
SUITE_NAMES = {"api": "API tests", "ui": "UI tests (Playwright)", "perf": "Performance (Locust)"}
SEVERITY = {"high": allure.severity_level.CRITICAL, "medium": allure.severity_level.NORMAL}


@pytest.fixture(autouse=True)
def _allure_labels(request):
    """Group tests in the Allure report by requirement category (epic) and requirement (feature),
    using the same @pytest.mark.req markers as the traceability matrix."""
    item = request.node
    reqs = [REQUIREMENTS[r] for r in _reqs(item) if r in REQUIREMENTS]
    allure.dynamic.title(_title(item))
    allure.dynamic.parent_suite(SUITE_NAMES.get(Path(str(item.fspath)).parent.name, "Other"))
    for req in reqs:
        allure.dynamic.epic(req["category"])
        allure.dynamic.feature(f"{req['id']} {req['title']}")
    if reqs:
        worst = "high" if any(r["criticality"] == "high" for r in reqs) else "medium"
        allure.dynamic.severity(SEVERITY[worst])
    if item.get_closest_marker("smoke"):
        allure.dynamic.tag("smoke")


# ----- traceability plugin -------------------------------------------------------


def pytest_configure(config):
    config._trace_results = {}
    (ROOT / "reports").mkdir(exist_ok=True)


def _title(item) -> str:
    doc = getattr(item.function, "__doc__", None) or ""
    return doc.strip().splitlines()[0] if doc.strip() else item.name


def _reqs(item) -> list[str]:
    ids: list[str] = []
    for mark in item.iter_markers("req"):
        ids.extend(mark.args)
    return sorted(set(ids))


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(session, config, items):
    """Write the catalog of ALL collected test cases before -m filtering deselects any."""
    if config.getoption("collectonly") and not items:
        return
    full_run = all(Path(str(a)).resolve() in (ROOT, ROOT / "tests") for a in config.args) if config.args else True
    if not full_run:
        return  # a partial run must not overwrite the full catalog
    TRACE_DIR.mkdir(parents=True, exist_ok=True)
    catalog = [
        {
            "nodeid": item.nodeid,
            "title": _title(item),
            "reqs": _reqs(item),
            "suite": Path(str(item.fspath)).parent.name,
        }
        for item in items
    ]
    (TRACE_DIR / "catalog.json").write_text(json.dumps({"tests": catalog}, indent=2), encoding="utf-8")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    results = item.config._trace_results
    entry = results.setdefault(item.nodeid, {"nodeid": item.nodeid, "reqs": _reqs(item), "outcome": "passed"})
    if report.failed:
        entry["outcome"] = "failed" if report.when == "call" else "error"
    elif report.skipped and entry["outcome"] == "passed":
        entry["outcome"] = "skipped"
    if report.when == "call":
        entry["duration_s"] = round(report.duration, 3)


def pytest_sessionfinish(session):
    results = session.config._trace_results
    if not results or session.config.getoption("collectonly"):
        return
    default_suite = "perf" if session.config.option.markexpr.strip() == "perf" else "functional"
    suite = os.getenv("TRACE_SUITE", default_suite)
    TRACE_DIR.mkdir(parents=True, exist_ok=True)
    (TRACE_DIR / f"results-{suite}.json").write_text(
        json.dumps({"suite": suite, "results": list(results.values())}, indent=2), encoding="utf-8"
    )
