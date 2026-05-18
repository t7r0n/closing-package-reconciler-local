# Closing Package Reconciler Local

A deterministic local harness for reconciling critical loan facts across a closing package. It turns Note, disclosure, security instrument, SMART document, wire, and system-of-record extracts into one canonical fact graph, then reports where the package disagrees with itself.

The project is intentionally offline-first. It uses synthetic fixtures, local DuckDB storage, a CLI, a small HTTP tool surface, and a static dashboard so the workflow can be tested on a laptop without external services.

## Quickstart

```bash
uv sync --extra dev
uv run closing-reconciler init-demo --force
uv run closing-reconciler run-suite
uv run closing-reconciler dashboard
uv run closing-reconciler verify
```

Open `outputs/dashboard.html` after running the dashboard command.

## What It Proves

- Cross-document defects are separate from single-document completeness checks.
- A canonical field identifier makes reconciliation deterministic and explainable.
- SMART-document data/view disagreements can be pinned and elevated before downstream custody or funding workflows.
- Local synthetic validation can measure recall, false positives, latency, and baseline miss rate without customer data.

## CLI

```bash
uv run closing-reconciler init-demo --force
uv run closing-reconciler check package-0051 --output outputs/report.json
uv run closing-reconciler run-suite
uv run closing-reconciler benchmark --iterations 100
uv run closing-reconciler export-demo-pack
uv run closing-reconciler serve --host 127.0.0.1 --port 8796
```

The JSONL loop supports local agent/tool testing:

```bash
printf '{"tool":"check","arguments":{"package_id":"package-0051"}}\n' | uv run closing-reconciler tool-loop
```

## Validation Gates

The verifier expects:

- at least 250 packages, including 50 clean packages and 200 injected mismatch packages
- recall at or above `0.98`
- zero false positives on clean packages
- p50 reconciliation latency under 2 seconds
- baseline single-document checks missing cross-document defects that the reconciler catches

## Repository Hygiene

Generated data, dashboards, benchmark outputs, runtime stores, caches, and virtual environments are ignored. Public source contains only deterministic synthetic fixtures and local execution code.
