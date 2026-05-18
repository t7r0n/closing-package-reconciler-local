from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


class Source(StrEnum):
    NOTE = "note"
    DISCLOSURE = "disclosure"
    SECURITY = "security_instrument"
    SMART_DATA = "smart_document_data"
    SMART_VIEW = "smart_document_view"
    WIRE = "wire"
    SYSTEM = "system_of_record"


class FieldKind(StrEnum):
    MONEY = "money"
    RATE = "rate"
    NAME = "name"
    IDENTIFIER = "identifier"


class Severity(StrEnum):
    COSMETIC = "cosmetic"
    WILL_NOT_RECORD = "will_not_record"
    WILL_NOT_FUND = "will_not_fund"
    WILL_NOT_SECURITIZE = "will_not_securitize"


class LoanFact(BaseModel):
    field_id: str
    label: str
    source: Source
    kind: FieldKind
    value: str
    package_page: int = Field(ge=1)


class ExpectedMismatch(BaseModel):
    field_id: str
    category: str
    severity: Severity
    sources: tuple[Source, ...]


class ClosingPackage(BaseModel):
    package_id: str
    label: str
    case_type: str
    facts: tuple[LoanFact, ...]
    expected_mismatches: tuple[ExpectedMismatch, ...] = ()


class ReconciliationFinding(BaseModel):
    package_id: str
    field_id: str
    label: str
    severity: Severity
    category: str
    sources: tuple[Source, ...]
    values: dict[str, str]
    message: str
    baseline_single_doc_passed: bool


class PackageReport(BaseModel):
    package_id: str
    label: str
    finding_count: int
    findings: tuple[ReconciliationFinding, ...]
    latency_ms: int
    baseline_single_doc_passed: bool


class SuiteSummary(BaseModel):
    package_count: int
    clean_package_count: int
    mismatch_package_count: int
    expected_mismatch_count: int
    detected_mismatch_count: int
    false_positive_count: int
    recall: float
    p50_latency_ms: int
    baseline_missed_defects: int
    pass_gates: bool
