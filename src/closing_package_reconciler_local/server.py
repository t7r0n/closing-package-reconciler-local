from __future__ import annotations

from fastapi import FastAPI, HTTPException

from .engine import ClosingPackageReconciler, store_counts
from .models import project_root

app = FastAPI(title="Closing Package Reconciler Local")


@app.get("/health")
def health() -> dict[str, object]:
    counts = store_counts(project_root())
    return {"ok": True, **counts}


@app.get("/tools/check")
def check(package_id: str) -> dict[str, object]:
    try:
        return ClosingPackageReconciler().check(package_id).model_dump()
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/tools/run-suite")
def run_suite() -> dict[str, object]:
    summary, _ = ClosingPackageReconciler().run_suite()
    return summary.model_dump()
