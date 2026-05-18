from __future__ import annotations

from decimal import Decimal

from .models import ClosingPackage, ExpectedMismatch, FieldKind, LoanFact, Severity, Source

LOAN_AMOUNT = "/MESSAGE/DEAL/LOANS/LOAN/LoanDetail/LoanAmount"
NOTE_RATE = "/MESSAGE/DEAL/LOANS/LOAN/LoanDetail/NoteRatePercent"
BORROWER_NAME = "/MESSAGE/DEAL/PARTIES/Borrower/FullName"
SMART_IDENTIFIER = "/MESSAGE/DEAL/LOANS/LOAN/LoanIdentifiers/SmartDocumentIdentifier"
CASH_TO_CLOSE = "/MESSAGE/DEAL/CLOSING/ClosingCashToCloseAmount"
WIRE_AMOUNT = "/MESSAGE/DEAL/WIRE/WireAmount"

FIELD_LABELS = {
    LOAN_AMOUNT: "Loan amount",
    NOTE_RATE: "Note rate",
    BORROWER_NAME: "Borrower full name",
    SMART_IDENTIFIER: "SMART document identifier",
    CASH_TO_CLOSE: "Cash to close",
    WIRE_AMOUNT: "Wire amount",
}


def packages() -> list[ClosingPackage]:
    rows: list[ClosingPackage] = []
    for idx in range(1, 51):
        rows.append(_package(idx, "clean", None))
    scenarios = (
        "penny_cash_to_close",
        "loan_amount_transposition",
        "borrower_name_format",
        "smart_data_view_identifier",
        "wire_amount_short",
    )
    package_idx = 51
    for scenario in scenarios:
        for _ in range(40):
            rows.append(_package(package_idx, scenario, scenario))
            package_idx += 1
    return rows


def _package(idx: int, case_type: str, mutation: str | None) -> ClosingPackage:
    seed = Decimal(idx)
    loan_amount = Decimal("420000.00") + seed * Decimal("250")
    cash_to_close = Decimal("14875.35") + seed
    wire_amount = loan_amount + cash_to_close
    rate = Decimal("6.625")
    borrower = f"Jordan Taylor {idx:03d}"
    smart_id = f"SDOC{2026000000 + idx}"

    values = {
        LOAN_AMOUNT: {
            Source.NOTE: _money(loan_amount),
            Source.DISCLOSURE: _money(loan_amount),
            Source.SECURITY: _money(loan_amount),
            Source.SMART_DATA: _money(loan_amount),
            Source.SMART_VIEW: _money(loan_amount),
            Source.SYSTEM: _money(loan_amount),
        },
        NOTE_RATE: {
            Source.NOTE: _rate(rate),
            Source.DISCLOSURE: _rate(rate),
            Source.SMART_DATA: _rate(rate),
            Source.SMART_VIEW: _rate(rate),
            Source.SYSTEM: _rate(rate),
        },
        BORROWER_NAME: {
            Source.NOTE: borrower,
            Source.DISCLOSURE: borrower,
            Source.SECURITY: borrower,
            Source.SYSTEM: borrower,
        },
        SMART_IDENTIFIER: {
            Source.SMART_DATA: smart_id,
            Source.SMART_VIEW: smart_id,
            Source.SYSTEM: smart_id,
        },
        CASH_TO_CLOSE: {
            Source.DISCLOSURE: _money(cash_to_close),
            Source.SYSTEM: _money(cash_to_close),
        },
        WIRE_AMOUNT: {
            Source.WIRE: _money(wire_amount),
            Source.SYSTEM: _money(wire_amount),
        },
    }
    expected: list[ExpectedMismatch] = []

    if mutation == "penny_cash_to_close":
        values[CASH_TO_CLOSE][Source.DISCLOSURE] = _money(cash_to_close + Decimal("0.01"))
        expected.append(
            _expected(CASH_TO_CLOSE, "rounding_delta", Severity.COSMETIC, (Source.DISCLOSURE, Source.SYSTEM))
        )
    elif mutation == "loan_amount_transposition":
        values[LOAN_AMOUNT][Source.DISCLOSURE] = _money(loan_amount - Decimal("9000"))
        expected.append(
            _expected(
                LOAN_AMOUNT,
                "principal_transposition",
                Severity.WILL_NOT_FUND,
                (Source.NOTE, Source.DISCLOSURE),
            )
        )
    elif mutation == "borrower_name_format":
        values[BORROWER_NAME][Source.SECURITY] = borrower.replace("Jordan Taylor", "Jordan T.")
        expected.append(
            _expected(
                BORROWER_NAME,
                "recording_name_disagreement",
                Severity.WILL_NOT_RECORD,
                (Source.NOTE, Source.SECURITY),
            )
        )
    elif mutation == "smart_data_view_identifier":
        values[SMART_IDENTIFIER][Source.SMART_VIEW] = f"SDOC{3026000000 + idx}"
        expected.append(
            _expected(
                SMART_IDENTIFIER,
                "smart_data_view_disagreement",
                Severity.WILL_NOT_SECURITIZE,
                (Source.SMART_DATA, Source.SMART_VIEW),
            )
        )
    elif mutation == "wire_amount_short":
        values[WIRE_AMOUNT][Source.WIRE] = _money(wire_amount - Decimal("5000"))
        expected.append(_expected(WIRE_AMOUNT, "wire_shortfall", Severity.WILL_NOT_FUND, (Source.WIRE, Source.SYSTEM)))

    facts: list[LoanFact] = []
    for page, (field_id, source_values) in enumerate(values.items(), start=1):
        kind = _kind(field_id)
        for source, value in source_values.items():
            facts.append(
                LoanFact(
                    field_id=field_id,
                    label=FIELD_LABELS[field_id],
                    source=source,
                    kind=kind,
                    value=value,
                    package_page=page,
                )
            )
    return ClosingPackage(
        package_id=f"package-{idx:04d}",
        label=f"{case_type.replace('_', ' ').title()} #{idx:04d}",
        case_type=case_type,
        facts=tuple(facts),
        expected_mismatches=tuple(expected),
    )


def _money(value: Decimal) -> str:
    return f"{value.quantize(Decimal('0.01'))}"


def _rate(value: Decimal) -> str:
    return f"{value.quantize(Decimal('0.001'))}"


def _kind(field_id: str) -> FieldKind:
    if field_id in {LOAN_AMOUNT, CASH_TO_CLOSE, WIRE_AMOUNT}:
        return FieldKind.MONEY
    if field_id == NOTE_RATE:
        return FieldKind.RATE
    if field_id == BORROWER_NAME:
        return FieldKind.NAME
    return FieldKind.IDENTIFIER


def _expected(field_id: str, category: str, severity: Severity, sources: tuple[Source, ...]) -> ExpectedMismatch:
    return ExpectedMismatch(field_id=field_id, category=category, severity=severity, sources=sources)
