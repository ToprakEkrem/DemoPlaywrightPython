# Test Plan: Airspace Zone Manager, Release 1.0

| Document | AZM-STP-001 |
|---|---|
| Version | 1.0 |
| Status | Approved for execution (demo) |
| Date | 2026-12-17 |
| Requirement baseline | AZM-SRS 1.0 (`requirements/system-requirements.yaml`) |
| Author | Test Lead |

> This is a demonstration project. The system, its requirements and its data are
> fictional and simplified; the structure follows IEEE 29119-3 / ISTQB test planning practice.

## 1. Purpose

This plan defines how Release 1.0 of the Airspace Zone Manager (AZM) is verified against
its system requirements, which evidence is produced, and which criteria decide whether
the release can be handed over to the client for acceptance testing.

## 2. Test items

| Item | Version | Description |
|---|---|---|
| AZM backend | 1.0.0 | Python / FastAPI REST API: zones, drafts, publication, history, roles |
| AZM frontend | 1.0.0 | React single-page application with Leaflet map |
| Seed data | 1.0 | Fictional zones around Brussels, used as a known test baseline |

## 3. Scope

### 3.1 In scope

| Area | Requirements | Test levels |
|---|---|---|
| Authentication and roles / permissions | REQ-001 – REQ-005 | API, UI |
| Data integrity: vertical limits, geometry, names | REQ-006 – REQ-008 | API (exhaustive), UI (representative) |
| Versioning workflow, audit trail, lost-update protection | REQ-009 – REQ-012 | API, UI, multi-user end-to-end |
| Map visualisation | REQ-013 | UI, cross-checked against API data |
| Degraded modes: outage, server error, slow backend | REQ-014, REQ-015 | UI with network fault injection |
| Performance, endurance | REQ-016, REQ-017 | Locust load tests |
| Robustness against malformed input | REQ-018 | API negative / fuzz-style tests |
| Static analysis and dependency vulnerabilities | Quality gate | ruff, bandit, pip-audit, npm audit |

### 3.2 Out of scope (this release)

* Cross-browser testing beyond Chromium (Firefox/WebKit are one flag away: `--browser firefox`).
* Accessibility audit (WCAG): planned for Release 1.1.
* Migration of legacy data: covered by a separate data migration test plan.
* Penetration testing: performed by the client's security team.

## 4. Test approach

### 4.1 Test levels and types

| Level / type | Tooling | Purpose |
|---|---|---|
| API tests | pytest + httpx | Business rules, permissions, validation, versioning. Fast and exhaustive. |
| UI tests | Playwright (Python) | User workflows per role, map rendering, error presentation, degraded modes. |
| End-to-end multi-user | Playwright, several browser contexts | Editor, approver and viewer working at the same time. |
| Performance / endurance | Locust, run from pytest | Response time under load, stability and memory over time. |
| Static analysis | ruff, bandit, pip-audit, npm audit | Code quality and known vulnerabilities, gate before test execution. |

The automation follows the test pyramid: most checks run at API level (~120 test cases,
under one minute); UI tests (~26) focus on what only the UI can show.

### 4.2 Test design techniques

| Technique | Applied to | Example |
|---|---|---|
| Boundary value analysis | Vertical limits, polygon size, coordinates | 0 / 66000 / 66001 ft, 4 / 500 / 501 points, ±90 / ±180 |
| Equivalence partitioning | Data types, zone types | integer vs decimal vs string vs null vs boolean |
| Decision table | Role × action permission matrix | 3 roles × 7 actions = 21 test cases (`test_permissions.py`) |
| State transition | Zone lifecycle | DRAFT → PUBLISHED → PENDING_CHANGES → PUBLISHED, discard paths |
| Error guessing / fuzzing | Robustness | NaN, Infinity, 100k points, deep nesting, injection strings |
| Concurrency scenarios | Lost update | Two editors on the same revision; approver publishing a stale draft |
| Fault injection | Degraded modes | Network down, HTTP 500/503, hanging requests (Playwright `page.route`) |

### 4.3 Traceability

* Every requirement has a unique ID in the baseline file.
* Every automated test case carries `@pytest.mark.req("REQ-xxx")`; its docstring is the test case title.
* `tools/traceability.py` produces forward (requirement → test cases) and backward
  (test case → requirement) traceability, with the result of the latest run.
* The CI pipeline **fails** if a requirement has no test, a test has no or an unknown
  requirement, or a linked test fails. The release gate additionally requires all linked
  tests to be executed (`--require-executed`).
* In the client project, test cases are created and linked in the client's test management
  framework; the requirement IDs on the tests keep both sides in sync.

### 4.4 Test data and environment

* Each test starts from the same known seed data (`POST /api/test/reset`, only enabled when
  `APP_ENV=test`). Tests create their own data with unique names, so they are independent and
  can run in any order.
* External services are isolated: map tiles are stubbed in UI tests.
* CI environment: Azure DevOps (`azure-pipelines.yml`), with GitHub Actions and Jenkins equivalents.
  Local runs: `scripts/run-all.ps1`.

## 5. Entry and exit criteria

### 5.1 Entry criteria (start of a full test cycle)

1. Feature freeze declared; release candidate build available and deployed to the test environment.
2. Requirement baseline frozen and reviewed; traceability shows every requirement covered by at least one test.
3. Static analysis gate green (no open high/medium security findings).
4. Smoke tests (`pytest -m smoke`) pass.

### 5.2 Exit criteria (release can be handed over)

1. 100 % of requirements covered and executed; 100 % of high-criticality requirements passed.
2. No open defects of severity Critical or High. Medium/Low defects documented with a workaround and accepted by the client.
3. Non-functional thresholds met (REQ-016, REQ-017).
4. No open high-severity findings from static analysis or vulnerability scanning.
5. Test summary report issued and reviewed.

### 5.3 Suspension and resumption

Testing is suspended when the smoke tests fail, the environment is unavailable, or a blocking
defect prevents more than 25 % of the planned tests. It resumes after a fixed build passes the smoke tests.

## 6. Release test cycle

The project ships a release every quarter. Per release:

| Step | Activity | Output |
|---|---|---|
| Sprints | User story / ticket review; tests written with the feature; CI on every commit | Tests linked to requirements |
| Feature freeze | **Full test cycle**: all API, UI, performance tests, plus exploratory sessions | Cycle 1 results, defect reports |
| Fix period | Defects fixed and retested; regression on affected areas | Fix verification |
| Follow-up cycle | **Follow-up cycle** on the fixed build: full automated regression | Cycle 2 results |
| Handover | Test summary report, traceability matrix, evidence archive | Formal deliverables |
| Acceptance | Support the client's acceptance testing; share test cases and data | Acceptance support |

Nightly runs execute the full regression plus a longer endurance test (1 h, configurable).

## 7. Defect management

| Severity | Definition | Example |
|---|---|---|
| Critical | Wrong or lost airspace data, security breach, no workaround | Published version silently overwritten |
| High | Requirement not met, server error, permission bypass | Malformed input gives HTTP 500 |
| Medium | Requirement partly met, workaround exists | Wrong message text on validation error |
| Low | Cosmetic or testability issue | Missing test hook on a UI element |

Each defect records: ID, build, steps, expected vs actual, evidence (logs, Playwright trace),
severity, linked requirement, fix version and retest result.

## 8. Risks and mitigations

| Risk | Impact | Mitigation |
|---|---|---|
| Data integrity errors in published airspace data | Critical | Exhaustive API validation tests, versioning tests, four-eyes publication |
| Concurrent edits overwrite each other | High | Revision checks; explicit concurrency tests |
| Flaky UI tests undermine confidence | Medium | Web-first assertions, no fixed sleeps, isolated data, stubbed external services, traces on failure |
| Performance environment differs from production | Medium | Thresholds per environment; trend comparison between runs; production-like run before handover |
| Requirements change late in the release | Medium | Traceability gate shows impact immediately |

## 9. Deliverables

* This test plan
* Requirements traceability matrix (`reports/traceability.html`, generated per run)
* Test execution reports (`reports/test-report.html`, JUnit results in CI)
* Performance reports (`reports/perf/*.html`)
* Test summary report per release (`docs/test-report-R1.0.md`)
* Defect reports

## 10. Regulatory context (to be confirmed with the client)

For ATM/ANS ground software, assurance evidence is typically expected according to the
applicable EASA framework (e.g. Regulation (EU) 2017/373) and the software assurance level
agreed with the client. Airspace data additionally falls under aeronautical data quality
requirements (accuracy, integrity, traceability of changes). This plan supports that by
keeping requirement-to-test traceability, an audit trail of every published version, and
archived, reproducible test evidence per release.
