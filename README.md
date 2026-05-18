# Closing Package Reconciler Local

A deterministic local harness for reconciling critical loan facts across a closing package. It turns Note, disclosure, security instrument, SMART document, wire, and system-of-record extracts into one canonical fact graph, then reports where the package disagrees with itself.

The project is intentionally offline-first. It uses synthetic fixtures, local DuckDB storage, a CLI, a small HTTP tool surface, and a static dashboard so the workflow can be tested on a laptop without external services.

## Context

Local deterministic cross-document closing-package reconciliation harness.

## Scoring model

- Cross-document defects are separate from single-document completeness checks.
- A canonical field identifier makes reconciliation deterministic and explainable.
- SMART-document data/view disagreements can be pinned and elevated before downstream custody or funding workflows.
- Local synthetic validation can measure recall, false positives, latency, and baseline miss rate without customer data.

## Execution

```bash
uv sync --extra dev
uv run closing-reconciler init-demo --force
uv run closing-reconciler run-suite
uv run closing-reconciler dashboard
uv run closing-reconciler verify
```

```bash
uv run closing-reconciler init-demo --force
uv run closing-reconciler check package-0051 --output outputs/report.json
uv run closing-reconciler run-suite
uv run closing-reconciler benchmark --iterations 100
uv run closing-reconciler export-demo-pack
uv run closing-reconciler serve --host 127.0.0.1 --port 8796
```

## Audit trail

- `outputs/summary.json` for headline metrics and gate status
- `outputs/reports.json` for per-case results
- `outputs/dashboard.html` for visual inspection
- `outputs/demo-pack.zip` or `outputs/demo_pack/` for portable review

## Validation commands

```bash
uv run ruff check .
uv run pytest -q
uv run closing-reconciler verify
```

## Synthetic data

Every example in `closing-package-reconciler-local` is fabricated for repeatability. Generated outputs are rebuildable artifacts, not source material.
