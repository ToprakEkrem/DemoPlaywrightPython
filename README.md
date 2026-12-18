# Airspace Zone Manager: QA Showcase

A complete, requirement-driven test approach for a small React + Python web application
that manages airspace zones (CTR, TMA, restricted and danger areas) with roles, a
draft → publish versioning workflow and a map.

The application is only the system under test. **The point of this repository is the test approach:**
requirements → test cases → automation → CI quality gates → formal release evidence.

> Fictional demo data: shapes and limits are approximate and not for operational use.

## Latest results (no need to run anything)

The [`reports/`](reports/) folder holds the evidence of the latest full run: **18/18 requirements
covered and passed, 148/148 test cases passed**.

| Report | Read on GitHub | Interactive version (GitHub Pages) |
|---|---|---|
| Requirements traceability matrix | [`reports/traceability.md`](reports/traceability.md) | [traceability.html](https://toprakekrem.github.io/DemoPlaywrightPython/reports/traceability.html) |
| Test results dashboard (Allure) | — | [allure-report](https://toprakekrem.github.io/DemoPlaywrightPython/reports/allure-report/index.html) |
| Load test (Locust) | — | [load.html](https://toprakekrem.github.io/DemoPlaywrightPython/reports/perf/load.html) |
| Endurance test (Locust) | — | [endurance.html](https://toprakekrem.github.io/DemoPlaywrightPython/reports/perf/endurance.html) |
| Test summary report, Release 1.0 | [`docs/test-report-R1.0.md`](docs/test-report-R1.0.md) | — |

GitHub shows `.html` files as source code, so the interactive reports are served through
GitHub Pages (links above). The Allure report is about 17 MB and takes a moment to load.

## What is in here

| | What | Where |
|---|---|---|
| 📋 | 18 system requirements with IDs, criticality and verification method | [`requirements/system-requirements.yaml`](requirements/system-requirements.yaml) |
| 📝 | Test plan (scope, techniques, entry/exit criteria, release cycle, risks) | [`docs/test-plan.md`](docs/test-plan.md) |
| 📊 | Test summary report for Release 1.0, including 2 real defects found | [`docs/test-report-R1.0.md`](docs/test-report-R1.0.md) |
| 🤖 | How Playwright's AI agents (planner, generator, healer) would fit, with review rules | [`docs/playwright-agents.md`](docs/playwright-agents.md) |
| 🔗 | Requirements traceability matrix generator + CI gate | [`tools/traceability.py`](tools/traceability.py) |
| 🔌 | 120 API tests: permission matrix, boundary values, versioning, concurrency, robustness | [`tests/api/`](tests/api/) |
| 🎭 | 26 Playwright tests: page objects, multi-user end-to-end, map checks, fault injection | [`tests/ui/`](tests/ui/) |
| 🚀 | Locust load + endurance tests with thresholds, run from pytest | [`tests/perf/`](tests/perf/) |
| ⚙️ | CI/CD: Azure DevOps, GitHub Actions, Jenkins | [`azure-pipelines.yml`](azure-pipelines.yml), [`.github/workflows/ci.yml`](.github/workflows/ci.yml), [`Jenkinsfile`](Jenkinsfile) |
| 🛡️ | Static analysis and vulnerability gates: ruff, bandit, pip-audit, npm audit | [`pyproject.toml`](pyproject.toml) |

## Architecture

```
frontend/  React 19 + Vite + react-leaflet       (built into frontend/dist)
backend/   FastAPI: auth, roles, zones, drafts,  (serves the API and the built frontend)
           publication, history, validation
tests/
  conftest.py        starts the app, per-role API clients, traceability plugin
  support/           API client, test data builders, test accounts
  api/               pytest + httpx
  ui/pages/          Playwright page objects
  ui/                Playwright tests
  perf/              Locust profile + threshold checks
tools/traceability.py   requirement ↔ test matrix and quality gate
```

## Quick start (Windows)

Prerequisites: Python 3.12+, Node.js 20+.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
npm --prefix frontend ci
npm --prefix frontend run build
```

Run everything (static analysis, API + UI tests, performance, traceability gate) and open the reports:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run-all.ps1 -Python .\.venv\Scripts\python.exe
```

Start the application for a live demo (http://127.0.0.1:8000):

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-app.ps1 -Python .\.venv\Scripts\python.exe
```

(`-ExecutionPolicy Bypass` is needed because Windows blocks local `.ps1` scripts by default.)

Demo accounts: `viewer / viewer123`, `editor / editor123`, `approver / approver123`.

Useful test commands:

```powershell
pytest -m smoke                      # 29 fast checks for every commit
pytest -m api                        # API suite
pytest -m ui --headed --slowmo 300   # watch the browser tests
pytest -m perf -s                    # Locust load + endurance
python tools/traceability.py --require-executed
```

### Test report (Allure)

Every run writes Allure results to `reports/allure-results`. `run-all.ps1` turns them into one
HTML file, `reports/allure-report/index.html`, which opens with a double-click. Tests are grouped
by suite → requirement category → requirement, using the same `@pytest.mark.req` markers as the
traceability matrix. Severity is derived from the requirement's criticality.

```powershell
npx allure generate reports/allure-results --clean   # settings in allurerc.mjs
```

A test that verifies several requirements appears under each of them, so the group totals add
up to more than the number of tests.

## Design choices worth discussing

**Traceability is enforced, not documented afterwards.** Each test carries
`@pytest.mark.req("REQ-xxx")`. A pytest plugin records the catalog and the results, and
`tools/traceability.py` builds forward and backward traceability. CI fails on an uncovered
requirement, an orphan test, an unknown requirement ID or a failing linked test.

**The test pyramid is used on purpose.** Business rules are tested exhaustively at API level
(fast, stable). The UI tests cover what only the UI can show: workflows per role, the map,
error presentation and degraded modes.

**Permissions are a decision table.** `test_permissions.py` holds a role × action matrix:
21 cells, each one a test case. Adding a role or an endpoint means adding a row.

**Data integrity is tested with real techniques.** Boundary values (0 / 66000 / 66001 ft,
4 / 500 / 501 points), equivalence classes for types, state transitions for the lifecycle,
and concurrency scenarios for lost updates (including an approver publishing a stale draft).

**Degraded modes use fault injection, not a broken environment.** Playwright's `page.route`
simulates network outages, HTTP 500/503 and hanging requests. The tests are deterministic
and need no infrastructure changes.

**Flakiness is designed out.** Web-first assertions with no sleeps, fresh seed data per test,
unique names for created data, stubbed map tiles, and Playwright traces kept on failure.

**Non-functional checks are part of traceability.** Locust runs headless from pytest, and its
CSV results are checked against the thresholds in REQ-016 and REQ-017. Endurance checks
error rate, response-time drift and server memory growth.

## Defects found by this test suite

* **DEF-001 (High):** `NaN` / `Infinity` in a request body produced HTTP 500. Validation
  worked, but the default error response echoed the input, which cannot be serialised. It was
  found by the robustness tests. The fix also stops the API from reflecting submitted input.
* **DEF-002 (Low):** map shapes rendered without their identifying classes, so map content could
  not be verified. It was found by the UI map tests.

Details are in the [test report](docs/test-report-R1.0.md).

## Interview demo script (about 5 minutes)

1. **Requirements (30 s):** open `requirements/system-requirements.yaml` and show REQ-011 (lost updates).
2. **Test case (60 s):** open `tests/api/test_versioning.py` and show
   `test_approver_cannot_publish_draft_changed_after_review`, with its requirement link and docstring as the title.
3. **Live run (90 s):** `pytest -m ui --headed --slowmo 300 -k "three_users or outage"`.
   Three users work at the same time, then the backend "goes down" and the UI stays usable.
4. **Evidence (60 s):** open `reports/traceability.html` (100 % coverage, 148/148 passed),
   then `docs/test-report-R1.0.md` (DEF-001 and how it was found).
5. **Pipeline (30 s):** open `azure-pipelines.yml` and walk through the stages: static analysis →
   build → API / UI / performance → traceability gate.
