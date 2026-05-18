from __future__ import annotations

import json
import statistics
import zipfile
from pathlib import Path

from .dashboard import render_dashboard
from .engine import ClosingPackageReconciler
from .models import SuiteSummary


def output_dir(root: Path) -> Path:
    path = root / "outputs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def run_suite_and_write(root: Path) -> SuiteSummary:
    reconciler = ClosingPackageReconciler(root)
    summary, reports = reconciler.run_suite()
    out = output_dir(root)
    (out / "summary.json").write_text(summary.model_dump_json(indent=2), encoding="utf-8")
    (out / "reports.json").write_text(
        json.dumps([report.model_dump() for report in reports], indent=2),
        encoding="utf-8",
    )
    (out / "dashboard.html").write_text(render_dashboard(summary, reports), encoding="utf-8")
    (out / "report.md").write_text(_markdown(summary), encoding="utf-8")
    return summary


def verify_outputs(root: Path) -> dict[str, bool]:
    summary = run_suite_and_write(root)
    out = output_dir(root)
    return {
        "summary_exists": (out / "summary.json").exists(),
        "reports_exists": (out / "reports.json").exists(),
        "dashboard_exists": (out / "dashboard.html").exists(),
        "demo_scale": summary.package_count >= 250 and summary.expected_mismatch_count >= 200,
        "recall_gate": summary.recall >= 0.98,
        "false_positive_gate": summary.false_positive_count == 0,
        "latency_gate": summary.p50_latency_ms < 2000,
        "baseline_gate": summary.baseline_missed_defects >= 200,
        "pass_gates": summary.pass_gates,
    }


def benchmark(root: Path, iterations: int = 100) -> dict[str, object]:
    latencies: list[int] = []
    recalls: list[float] = []
    false_positives: list[int] = []
    for _ in range(iterations):
        summary, _ = ClosingPackageReconciler(root).run_suite()
        latencies.append(summary.p50_latency_ms)
        recalls.append(summary.recall)
        false_positives.append(summary.false_positive_count)
    result = {
        "iterations": iterations,
        "median_p50_latency_ms": int(statistics.median(latencies)),
        "max_p50_latency_ms": max(latencies),
        "min_recall": min(recalls),
        "max_false_positive_count": max(false_positives),
        "pass_gates": min(recalls) >= 0.98 and max(false_positives) == 0 and max(latencies) < 2000,
    }
    out = output_dir(root)
    (out / "benchmark.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def export_demo_pack(root: Path) -> Path:
    run_suite_and_write(root)
    benchmark(root, iterations=10)
    out = output_dir(root)
    target = out / "demo-pack.zip"
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in ("summary.json", "reports.json", "benchmark.json", "dashboard.html", "report.md"):
            archive.write(out / name, arcname=name)
    return target


def _markdown(summary: SuiteSummary) -> str:
    return "\n".join(
        [
            "# Closing Package Reconciler Report",
            "",
            f"- Packages: {summary.package_count}",
            f"- Recall: {summary.recall}",
            f"- False positives: {summary.false_positive_count}",
            f"- p50 latency: {summary.p50_latency_ms}ms",
            f"- Baseline missed defects: {summary.baseline_missed_defects}",
            f"- Pass gates: {summary.pass_gates}",
            "",
        ]
    )
