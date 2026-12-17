"""Performance and endurance tests: Locust runs headless and the results are checked
against the requirement thresholds, so they appear in the traceability matrix.

Run:  pytest -m perf
Tune: PERF_USERS, PERF_DURATION, ENDURANCE_USERS, ENDURANCE_DURATION
      (CI uses short runs; a nightly job would run e.g. ENDURANCE_DURATION=4h)
"""

from __future__ import annotations

import csv
import os
import subprocess
import sys
from pathlib import Path

import psutil
import pytest

pytestmark = pytest.mark.perf

ROOT = Path(__file__).resolve().parents[2]
LOCUSTFILE = Path(__file__).with_name("locustfile.py")
OUT = ROOT / "reports" / "perf"

P95_LIMIT_MS = 300
MAX_MEMORY_GROWTH_MB = 100


def run_locust(base_url: str, name: str, users: int, duration: str) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    prefix = OUT / name
    cmd = [
        sys.executable, "-m", "locust",
        "-f", str(LOCUSTFILE),
        "--headless", "--only-summary",
        "--host", base_url,
        "-u", str(users), "-r", str(max(1, users // 2)),
        "-t", duration,
        "--csv", str(prefix), "--csv-full-history",
        "--html", f"{prefix}.html",
        "--exit-code-on-error", "0",
    ]  # fmt: skip
    completed = subprocess.run(cmd, capture_output=True, text=True, timeout=3 * 3600)  # nosec B603
    assert completed.returncode == 0, completed.stderr[-2000:]

    with open(f"{prefix}_stats.csv", newline="", encoding="utf-8") as f:
        aggregated = next(r for r in csv.DictReader(f) if r["Name"] == "Aggregated")
    with open(f"{prefix}_stats_history.csv", newline="", encoding="utf-8") as f:
        history = [r for r in csv.DictReader(f) if r["Name"] == "Aggregated" and r["95%"] not in ("N/A", "0")]
    return {"aggregated": aggregated, "history": history, "report": f"{prefix}.html"}


@pytest.mark.req("REQ-016")
def test_api_meets_response_time_target_under_nominal_load(base_url):
    """20 concurrent users: p95 below 300 ms and no errors."""
    users = int(os.getenv("PERF_USERS", "20"))
    result = run_locust(base_url, "load", users, os.getenv("PERF_DURATION", "20s"))
    stats = result["aggregated"]

    requests, failures = int(stats["Request Count"]), int(stats["Failure Count"])
    p95 = float(stats["95%"])
    print(f"\nLoad: {requests} requests, {failures} failures, p95 {p95} ms, {float(stats['Requests/s']):.1f} req/s")

    assert requests > 0, "no requests were made"
    assert failures == 0, f"{failures} failed requests, see {result['report']}"
    assert p95 < P95_LIMIT_MS, f"p95 {p95} ms >= {P95_LIMIT_MS} ms, see {result['report']}"


@pytest.mark.req("REQ-017")
def test_no_degradation_or_memory_growth_under_sustained_load(base_url, server):
    """Sustained load: no errors, late p95 at most 2x early p95, memory growth under 100 MB."""
    process = psutil.Process(server.pid) if server.pid else None
    memory_before = process.memory_info().rss if process else None

    result = run_locust(
        base_url,
        "endurance",
        int(os.getenv("ENDURANCE_USERS", "15")),
        os.getenv("ENDURANCE_DURATION", "40s"),
    )
    stats, history = result["aggregated"], result["history"]

    assert int(stats["Failure Count"]) == 0, f"errors under sustained load, see {result['report']}"
    assert len(history) >= 6, "run too short to compare early and late behaviour"

    window = max(3, len(history) // 4)
    early = max(float(r["95%"]) for r in history[:window])
    late = max(float(r["95%"]) for r in history[-window:])
    print(f"\nEndurance: early p95 {early} ms, late p95 {late} ms")
    assert late <= max(2 * early, 50), f"response times degraded: early p95 {early} ms -> late {late} ms"

    if process:
        growth_mb = (process.memory_info().rss - memory_before) / 1_048_576
        print(f"Server memory growth: {growth_mb:.1f} MB")
        assert growth_mb < MAX_MEMORY_GROWTH_MB, f"memory grew {growth_mb:.0f} MB"
