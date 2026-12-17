"""Build the requirements traceability matrix (RTM) from requirements and test results.

Inputs
  requirements/system-requirements.yaml   the requirement baseline
  reports/trace/catalog.json              every test case and the requirements it covers
                                          (written by tests/conftest.py at collection time)
  reports/trace/results-*.json            outcomes of each test run (one file per suite)

Outputs
  reports/traceability.md / .html         forward (REQ -> tests) and backward (test -> REQ) matrix

Exit code 1 (quality gate) when:
  * a requirement has no test                     (forward traceability gap)
  * a test references no or an unknown requirement (backward traceability gap)
  * a linked test failed
  * with --require-executed: a linked test was not run in this cycle

Usage:  python tools/traceability.py [--require-executed]
"""

from __future__ import annotations

import argparse
import html
import json
import sys
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
REQ_FILE = ROOT / "requirements" / "system-requirements.yaml"
TRACE_DIR = ROOT / "reports" / "trace"
OUT_DIR = ROOT / "reports"


def load_inputs() -> tuple[dict, list[dict], dict[str, dict]]:
    baseline = yaml.safe_load(REQ_FILE.read_text(encoding="utf-8"))
    catalog_file = TRACE_DIR / "catalog.json"
    if not catalog_file.exists():
        sys.exit(f"Missing {catalog_file}. Run pytest first.")
    catalog = json.loads(catalog_file.read_text(encoding="utf-8"))
    results: dict[str, dict] = {}
    for file in sorted(TRACE_DIR.glob("results-*.json")):
        for result in json.loads(file.read_text(encoding="utf-8"))["results"]:
            results[result["nodeid"]] = result
    return baseline, catalog["tests"], results


def requirement_status(outcomes: list[str]) -> str:
    if not outcomes:
        return "NOT COVERED"
    if any(o in ("failed", "error") for o in outcomes):
        return "FAIL"
    if all(o == "passed" for o in outcomes):
        return "PASS"
    if any(o == "passed" for o in outcomes):
        return "INCOMPLETE"
    return "NOT RUN"


def build(baseline: dict, tests: list[dict], results: dict[str, dict]) -> dict:
    reqs = {r["id"]: r for r in baseline["requirements"]}
    by_req: dict[str, list[dict]] = defaultdict(list)
    unknown_refs: list[tuple[str, str]] = []
    orphans: list[dict] = []

    rows_backward = []
    for test in tests:
        outcome = results.get(test["nodeid"], {}).get("outcome", "not run")
        entry = {**test, "outcome": outcome}
        rows_backward.append(entry)
        if not test["reqs"]:
            orphans.append(entry)
        for req_id in test["reqs"]:
            if req_id in reqs:
                by_req[req_id].append(entry)
            else:
                unknown_refs.append((test["nodeid"], req_id))

    rows_forward = []
    for req_id, req in reqs.items():
        linked = by_req.get(req_id, [])
        rows_forward.append(
            {
                **req,
                "tests": linked,
                "status": requirement_status([t["outcome"] for t in linked]),
            }
        )

    counts = defaultdict(int)
    for row in rows_forward:
        counts[row["status"]] += 1
    total = len(rows_forward)
    covered = total - counts["NOT COVERED"]
    executed = [t for t in rows_backward if t["outcome"] != "not run"]
    return {
        "baseline": baseline.get("baseline", ""),
        "generated": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "forward": rows_forward,
        "backward": rows_backward,
        "orphans": orphans,
        "unknown_refs": unknown_refs,
        "summary": {
            "requirements": total,
            "covered": covered,
            "coverage_pct": round(100 * covered / total, 1) if total else 0.0,
            "passed": counts["PASS"],
            "failed": counts["FAIL"],
            "incomplete": counts["INCOMPLETE"],
            "not_run": counts["NOT RUN"],
            "not_covered": counts["NOT COVERED"],
            "tests_total": len(rows_backward),
            "tests_executed": len(executed),
            "tests_passed": sum(1 for t in executed if t["outcome"] == "passed"),
            "tests_failed": sum(1 for t in executed if t["outcome"] in ("failed", "error")),
        },
    }


def render_markdown(m: dict) -> str:
    s = m["summary"]
    out = [
        "# Requirements Traceability Matrix",
        "",
        f"Baseline: **{m['baseline']}** | Generated: {m['generated']}",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Requirements | {s['requirements']} |",
        f"| Requirements covered by tests | {s['covered']} ({s['coverage_pct']} %) |",
        f"| Requirements passed / failed / incomplete / not run | "
        f"{s['passed']} / {s['failed']} / {s['incomplete']} / {s['not_run']} |",
        f"| Test cases executed / total | {s['tests_executed']} / {s['tests_total']} |",
        f"| Test cases passed / failed | {s['tests_passed']} / {s['tests_failed']} |",
        "",
        "## Forward traceability (requirement → test cases)",
        "",
        "| Requirement | Title | Criticality | Status | Test cases |",
        "|---|---|---|---|---|",
    ]
    for r in m["forward"]:
        tests = "<br>".join(f"`{t['nodeid']}` ({t['outcome']})" for t in r["tests"]) or "—"
        out.append(f"| {r['id']} | {r['title']} | {r['criticality']} | {r['status']} | {tests} |")
    out += [
        "",
        "## Backward traceability (test case → requirements)",
        "",
        "| Test case | Title | Requirements | Result |",
        "|---|---|---|---|",
    ]
    for t in m["backward"]:
        out.append(f"| `{t['nodeid']}` | {t['title']} | {', '.join(t['reqs']) or '—'} | {t['outcome']} |")
    if m["orphans"] or m["unknown_refs"]:
        out += ["", "## Traceability gaps", ""]
        out += [f"- Test without requirement: `{t['nodeid']}`" for t in m["orphans"]]
        out += [f"- Unknown requirement `{r}` referenced by `{n}`" for n, r in m["unknown_refs"]]
    return "\n".join(out) + "\n"


def _linked_tests_html(tests: list[dict]) -> str:
    e = html.escape
    items = [f"<div class=t><span class=o-{e(t['outcome'])}>●</span> {e(t['nodeid'])}</div>" for t in tests]
    return "".join(items) or "—"


def render_html(m: dict) -> str:
    e = html.escape
    s = m["summary"]
    forward_rows = "".join(
        f"<tr><td><b>{e(r['id'])}</b></td><td>{e(r['title'])}<div class='req-text'>{e(r['text'])}</div></td>"
        f"<td>{e(r['category'])}</td><td>{e(r['criticality'])}</td>"
        f"<td><span class='st st-{r['status'].replace(' ', '-').lower()}'>{e(r['status'])}</span></td>"
        f"<td>{_linked_tests_html(r['tests'])}</td></tr>"
        for r in m["forward"]
    )
    backward_rows = "".join(
        f"<tr><td><code>{e(t['nodeid'])}</code></td><td>{e(t['title'])}</td>"
        f"<td>{e(', '.join(t['reqs']) or '—')}</td><td class='o-{e(t['outcome'])}'>{e(t['outcome'])}</td></tr>"
        for t in m["backward"]
    )
    gaps = "".join(f"<li>Test without requirement: <code>{e(t['nodeid'])}</code></li>" for t in m["orphans"])
    gaps += "".join(f"<li>Unknown requirement <b>{e(r)}</b> in <code>{e(n)}</code></li>" for n, r in m["unknown_refs"])
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Traceability Matrix - {e(m["baseline"])}</title>
<style>
body{{font-family:system-ui,Segoe UI,sans-serif;margin:2rem;color:#1f2933}}
h1{{margin-bottom:.2rem}} .muted{{color:#64748b}}
.cards{{display:flex;gap:1rem;margin:1.5rem 0}} .card{{border:1px solid #dde3ea;border-radius:8px;padding:.8rem 1.2rem}}
.card b{{display:block;font-size:1.6rem}}
table{{border-collapse:collapse;width:100%;font-size:.85rem;margin-bottom:2rem}}
th,td{{border-bottom:1px solid #dde3ea;padding:.45rem;text-align:left;vertical-align:top}}
th{{background:#f1f5f9}} .req-text{{color:#64748b;font-size:.78rem;margin-top:.2rem}}
.st{{padding:.1rem .5rem;border-radius:999px;font-size:.75rem;font-weight:600;white-space:nowrap}}
.st-pass{{background:#dcfce7;color:#166534}} .st-fail,.st-not-covered{{background:#fee2e2;color:#991b1b}}
.st-incomplete,.st-not-run{{background:#fef3c7;color:#92400e}}
.o-passed{{color:#16a34a}} .o-failed,.o-error{{color:#dc2626}} .o-skipped,.o-not{{color:#d97706}}
.t{{font-family:Consolas,monospace;font-size:.78rem}}
</style></head><body>
<h1>Requirements Traceability Matrix</h1>
<p class="muted">Baseline {e(m["baseline"])} · generated {e(m["generated"])}</p>
<div class="cards">
<div class="card"><b>{s["coverage_pct"]} %</b>requirements covered</div>
<div class="card"><b>{s["passed"]}/{s["requirements"]}</b>requirements passed</div>
<div class="card"><b>{s["failed"]}</b>requirements failed</div>
<div class="card"><b>{s["tests_passed"]}/{s["tests_executed"]}</b>test cases passed</div>
</div>
{f"<h2>Traceability gaps</h2><ul>{gaps}</ul>" if gaps else ""}
<h2>Forward traceability: requirement → test cases</h2>
<table><tr><th>ID</th><th>Requirement</th><th>Category</th><th>Criticality</th><th>Status</th>
<th>Test cases</th></tr>{forward_rows}</table>
<h2>Backward traceability: test case → requirements</h2>
<table><tr><th>Test case</th><th>Title</th><th>Requirements</th><th>Result</th></tr>{backward_rows}</table>
</body></html>
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--require-executed",
        action="store_true",
        help="also fail when a requirement's tests were not all executed (release gate)",
    )
    args = parser.parse_args()

    matrix = build(*load_inputs())
    OUT_DIR.mkdir(exist_ok=True)
    (OUT_DIR / "traceability.md").write_text(render_markdown(matrix), encoding="utf-8")
    (OUT_DIR / "traceability.html").write_text(render_html(matrix), encoding="utf-8")
    (OUT_DIR / "traceability.json").write_text(json.dumps(matrix["summary"], indent=2), encoding="utf-8")

    s = matrix["summary"]
    print(
        f"Requirements: {s['requirements']}  covered: {s['coverage_pct']} %  "
        f"passed: {s['passed']}  failed: {s['failed']}  incomplete: {s['incomplete']}  "
        f"not run: {s['not_run']}  not covered: {s['not_covered']}"
    )
    print(f"Test cases: {s['tests_passed']}/{s['tests_executed']} passed ({s['tests_total']} in catalog)")

    problems = []
    if s["not_covered"]:
        problems.append(f"{s['not_covered']} requirement(s) without tests")
    if matrix["orphans"]:
        problems.append(f"{len(matrix['orphans'])} test(s) without a requirement")
    if matrix["unknown_refs"]:
        problems.append(f"{len(matrix['unknown_refs'])} reference(s) to unknown requirements")
    if s["failed"]:
        problems.append(f"{s['failed']} requirement(s) with failing tests")
    if args.require_executed and (s["incomplete"] or s["not_run"]):
        problems.append(f"{s['incomplete'] + s['not_run']} requirement(s) not fully executed")
    for p in problems:
        print(f"GATE FAILED: {p}")
    print(f"Report: {OUT_DIR / 'traceability.html'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
