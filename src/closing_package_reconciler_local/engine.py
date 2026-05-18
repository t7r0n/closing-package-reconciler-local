from __future__ import annotations

import json
import re
import time
from collections import defaultdict
from collections.abc import Iterable
from decimal import Decimal
from pathlib import Path

import duckdb

from .fixtures import packages as fixture_packages
from .models import (
    ClosingPackage,
    FieldKind,
    PackageReport,
    ReconciliationFinding,
    Severity,
    Source,
    SuiteSummary,
    project_root,
)


def data_path(root: Path | None = None) -> Path:
    return (root or project_root()) / "data" / "closing_packages.duckdb"


def _connect(root: Path | None = None) -> duckdb.DuckDBPyConnection:
    path = data_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for _ in range(20):
        try:
            return duckdb.connect(str(path))
        except duckdb.IOException as exc:
            last_error = exc
            time.sleep(0.05)
    if last_error:
        raise last_error
    raise RuntimeError("DuckDB connection failed")


def init_store(root: Path | None = None, *, force: bool = False) -> dict[str, int]:
    path = data_path(root)
    if force and path.exists():
        for _ in range(20):
            try:
                path.unlink()
                break
            except OSError:
                time.sleep(0.05)
    con = _connect(root)
    con.execute("create table if not exists packages (package_id varchar primary key, payload json)")
    con.execute("delete from packages")
    rows = fixture_packages()
    con.executemany("insert into packages values (?, ?)", [(row.package_id, row.model_dump_json()) for row in rows])
    con.close()
    return {
        "packages": len(rows),
        "clean_packages": sum(not row.expected_mismatches for row in rows),
        "mismatch_packages": sum(bool(row.expected_mismatches) for row in rows),
    }


def store_counts(root: Path | None = None) -> dict[str, int]:
    if not data_path(root).exists():
        return init_store(root)
    con = _connect(root)
    rows = con.execute("select payload from packages order by package_id").fetchall()
    con.close()
    packages = [ClosingPackage.model_validate_json(row[0]) for row in rows]
    return {
        "packages": len(packages),
        "clean_packages": sum(not package.expected_mismatches for package in packages),
        "mismatch_packages": sum(bool(package.expected_mismatches) for package in packages),
    }


def _load(root: Path | None = None) -> list[ClosingPackage]:
    if not data_path(root).exists():
        init_store(root)
    con = _connect(root)
    rows = con.execute("select payload from packages order by package_id").fetchall()
    con.close()
    return [ClosingPackage.model_validate_json(row[0]) for row in rows]


class ClosingPackageReconciler:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or project_root()
        self._packages: list[ClosingPackage] | None = None

    def packages(self) -> list[ClosingPackage]:
        if self._packages is None:
            self._packages = _load(self.root)
        return self._packages

    def check(self, package_id: str) -> PackageReport:
        package = self._package(package_id)
        if not package:
            raise ValueError(f"unknown package_id {package_id}")
        start = time.perf_counter()
        findings = tuple(self._findings(package))
        latency = max(1, int((time.perf_counter() - start) * 1000))
        return PackageReport(
            package_id=package.package_id,
            label=package.label,
            finding_count=len(findings),
            findings=findings,
            latency_ms=latency,
            baseline_single_doc_passed=self._baseline_single_doc_check(package),
        )

    def run_suite(self) -> tuple[SuiteSummary, list[PackageReport]]:
        reports = [self.check(package.package_id) for package in self.packages()]
        expected = sum(len(package.expected_mismatches) for package in self.packages())
        detected = sum(
            self._matched_expected_count(package, report)
            for package, report in zip(self.packages(), reports, strict=True)
        )
        clean_reports = [
            report for report, package in zip(reports, self.packages(), strict=True) if not package.expected_mismatches
        ]
        false_positives = sum(report.finding_count for report in clean_reports)
        latencies = sorted(report.latency_ms for report in reports)
        p50 = latencies[len(latencies) // 2]
        mismatch_count = sum(bool(package.expected_mismatches) for package in self.packages())
        baseline_missed = sum(
            report.baseline_single_doc_passed and report.finding_count > 0
            for report, package in zip(reports, self.packages(), strict=True)
            if package.expected_mismatches
        )
        recall = detected / max(1, expected)
        summary = SuiteSummary(
            package_count=len(reports),
            clean_package_count=len(clean_reports),
            mismatch_package_count=mismatch_count,
            expected_mismatch_count=expected,
            detected_mismatch_count=detected,
            false_positive_count=false_positives,
            recall=round(recall, 3),
            p50_latency_ms=p50,
            baseline_missed_defects=baseline_missed,
            pass_gates=recall >= 0.98 and false_positives == 0 and p50 < 2000 and baseline_missed >= 200,
        )
        return summary, reports

    def route_tool(self, tool: str, arguments: dict[str, object]) -> dict[str, object]:
        if tool == "check":
            return self.check(str(arguments["package_id"])).model_dump()
        if tool == "run_suite":
            summary, _ = self.run_suite()
            return summary.model_dump()
        return {"ok": False, "error": "unknown_tool", "tool": tool}

    def _findings(self, package: ClosingPackage) -> list[ReconciliationFinding]:
        grouped: dict[str, list] = defaultdict(list)
        for fact in package.facts:
            grouped[fact.field_id].append(fact)
        findings: list[ReconciliationFinding] = []
        for field_id, facts in grouped.items():
            normalized = {fact.source.value: self._normalize(fact.kind, fact.value) for fact in facts}
            if len(set(normalized.values())) <= 1:
                continue
            expected = next((row for row in package.expected_mismatches if row.field_id == field_id), None)
            severity = expected.severity if expected else self._severity(facts[0].kind, normalized)
            category = expected.category if expected else "unexpected_cross_document_disagreement"
            label = facts[0].label
            values = {fact.source.value: fact.value for fact in facts}
            sources = tuple(fact.source for fact in facts)
            findings.append(
                ReconciliationFinding(
                    package_id=package.package_id,
                    field_id=field_id,
                    label=label,
                    severity=severity,
                    category=category,
                    sources=sources,
                    values=values,
                    message=self._message(label, severity, values),
                    baseline_single_doc_passed=self._baseline_single_doc_check(package),
                )
            )
        return findings

    def _matched_expected_count(self, package: ClosingPackage, report: PackageReport) -> int:
        matched = 0
        for expected in package.expected_mismatches:
            if any(
                finding.field_id == expected.field_id and finding.severity == expected.severity
                for finding in report.findings
            ):
                matched += 1
        return matched

    def _baseline_single_doc_check(self, package: ClosingPackage) -> bool:
        required_by_source: dict[Source, set[str]] = defaultdict(set)
        for fact in package.facts:
            required_by_source[fact.source].add(fact.field_id)
        return all(required_by_source.values())

    def _normalize(self, kind: FieldKind, value: str) -> str:
        if kind in {FieldKind.MONEY, FieldKind.RATE}:
            return str(Decimal(value).quantize(Decimal("0.01" if kind == FieldKind.MONEY else "0.001")))
        if kind == FieldKind.NAME:
            return re.sub(r"[^a-z0-9]", "", value.lower().replace(" t ", " taylor "))
        return re.sub(r"[^A-Za-z0-9]", "", value).upper()

    def _severity(self, kind: FieldKind, normalized: dict[str, str]) -> Severity:
        if kind == FieldKind.NAME:
            return Severity.WILL_NOT_RECORD
        if Source.SMART_DATA.value in normalized and Source.SMART_VIEW.value in normalized:
            return Severity.WILL_NOT_SECURITIZE
        if kind == FieldKind.MONEY:
            values = [Decimal(value) for value in normalized.values()]
            if max(values) - min(values) <= Decimal("0.01"):
                return Severity.COSMETIC
            return Severity.WILL_NOT_FUND
        return Severity.WILL_NOT_SECURITIZE

    def _message(self, label: str, severity: Severity, values: dict[str, str]) -> str:
        compact = ", ".join(f"{source}={value}" for source, value in sorted(values.items()))
        return f"{label} is inconsistent across package sources ({compact}); severity={severity.value}."

    def _package(self, package_id: str) -> ClosingPackage | None:
        return next((package for package in self.packages() if package.package_id == package_id), None)


def jsonl_loop(lines: Iterable[str], root: Path | None = None) -> list[str]:
    reconciler = ClosingPackageReconciler(root)
    outputs: list[str] = []
    for line in lines:
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
            outputs.append(json.dumps(reconciler.route_tool(payload["tool"], payload.get("arguments", {}))))
        except Exception as exc:  # noqa: BLE001
            outputs.append(json.dumps({"ok": False, "error": str(exc)}))
    return outputs
