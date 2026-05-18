from __future__ import annotations

import json
import subprocess
import sys

from closing_package_reconciler_local.engine import ClosingPackageReconciler, init_store, jsonl_loop
from closing_package_reconciler_local.models import Severity
from closing_package_reconciler_local.runner import benchmark, export_demo_pack, run_suite_and_write, verify_outputs


def test_fixture_scale(tmp_path):
    counts = init_store(tmp_path, force=True)
    assert counts == {"packages": 250, "clean_packages": 50, "mismatch_packages": 200}


def test_clean_package_has_no_findings(tmp_path):
    init_store(tmp_path, force=True)
    report = ClosingPackageReconciler(tmp_path).check("package-0001")
    assert report.finding_count == 0
    assert report.baseline_single_doc_passed


def test_injected_mismatches_are_severe_and_baseline_misses(tmp_path):
    init_store(tmp_path, force=True)
    reconciler = ClosingPackageReconciler(tmp_path)
    report = reconciler.check("package-0091")
    assert report.finding_count == 1
    assert report.findings[0].severity == Severity.WILL_NOT_FUND
    assert report.baseline_single_doc_passed


def test_suite_outputs_and_benchmark(tmp_path):
    init_store(tmp_path, force=True)
    summary = run_suite_and_write(tmp_path)
    assert summary.package_count == 250
    assert summary.recall == 1.0
    assert summary.false_positive_count == 0
    assert summary.pass_gates
    checks = verify_outputs(tmp_path)
    assert all(checks.values())
    result = benchmark(tmp_path, iterations=3)
    assert result["pass_gates"]
    assert export_demo_pack(tmp_path).exists()


def test_jsonl_tool_loop(tmp_path):
    init_store(tmp_path, force=True)
    rows = jsonl_loop(['{"tool":"check","arguments":{"package_id":"package-0051"}}'], tmp_path)
    payload = json.loads(rows[0])
    assert payload["finding_count"] == 1
    assert payload["findings"][0]["severity"] == "cosmetic"


def test_cli_smoke():
    result = subprocess.run(
        [sys.executable, "-m", "closing_package_reconciler_local.cli", "init-demo", "--force"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert '"packages": 250' in result.stdout
