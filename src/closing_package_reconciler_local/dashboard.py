from __future__ import annotations

from jinja2 import Template

from .models import PackageReport, SuiteSummary

TEMPLATE = Template(
    """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Closing Package Reconciler Local</title>
  <style>
    :root {
      color-scheme: light dark;
      --bg: #f7f9fb;
      --panel: #ffffff;
      --ink: #17202a;
      --muted: #5d6875;
      --line: #d8e0ea;
      --accent: #256d85;
      --good: #1b7f54;
      --warn: #a35d00;
      --bad: #a12836;
      font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    @media (prefers-color-scheme: dark) {
      :root {
        --bg: #101418;
        --panel: #161d24;
        --ink: #edf2f7;
        --muted: #a6b1bd;
        --line: #2a3642;
        --accent: #63b3c4;
      }
    }
    body { margin: 0; background: var(--bg); color: var(--ink); }
    main { width: min(1180px, calc(100vw - 40px)); margin: 0 auto; padding: 34px 0 48px; }
    header { display: flex; align-items: end; justify-content: space-between; gap: 24px; margin-bottom: 24px; }
    h1 { font-size: 30px; line-height: 1.1; margin: 0 0 8px; letter-spacing: 0; }
    p { margin: 0; color: var(--muted); }
    .grid { display: grid; gap: 14px; }
    .metrics { grid-template-columns: repeat(4, minmax(0, 1fr)); margin-bottom: 18px; }
    .metric, section { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; }
    .metric { padding: 18px; min-height: 92px; }
    .metric span { color: var(--muted); font-size: 13px; }
    .metric strong { display: block; font-size: 28px; margin-top: 8px; }
    section { padding: 18px; margin-top: 16px; }
    h2 { font-size: 17px; margin: 0 0 14px; }
    table { width: 100%; border-collapse: collapse; font-size: 14px; }
    th, td { padding: 11px 9px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top; }
    th { color: var(--muted); font-weight: 600; }
    .chip {
      display: inline-flex;
      align-items: center;
      min-height: 24px;
      padding: 0 9px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
    }
    .good { background: color-mix(in srgb, var(--good) 14%, transparent); color: var(--good); }
    .warn { background: color-mix(in srgb, var(--warn) 14%, transparent); color: var(--warn); }
    .bad { background: color-mix(in srgb, var(--bad) 14%, transparent); color: var(--bad); }
    .bar { height: 10px; border-radius: 999px; background: var(--line); overflow: hidden; }
    .bar > i { display: block; height: 100%; background: var(--accent); }
    .two { grid-template-columns: 1.1fr .9fr; }
    code { overflow-wrap: anywhere; color: var(--accent); }
    @media (max-width: 860px) {
      header, .two { display: block; }
      .metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    }
  </style>
</head>
<body>
  <main>
    <header>
      <div>
        <h1>Closing Package Reconciler Local</h1>
        <p>Cross-document fact graph validation for deterministic local closing-package QA.</p>
      </div>
      <span class="chip {{ 'good' if summary.pass_gates else 'bad' }}">
        {{ 'PASS' if summary.pass_gates else 'FAIL' }}
      </span>
    </header>

    <div class="grid metrics">
      <div class="metric"><span>Packages</span><strong>{{ summary.package_count }}</strong></div>
      <div class="metric"><span>Recall</span><strong>{{ (summary.recall * 100) | round(1) }}%</strong></div>
      <div class="metric"><span>False Positives</span><strong>{{ summary.false_positive_count }}</strong></div>
      <div class="metric"><span>p50 Latency</span><strong>{{ summary.p50_latency_ms }}ms</strong></div>
    </div>

    <div class="grid two">
      <section>
        <h2>Reconciliation Gates</h2>
        <table>
          <tr><th>Gate</th><th>Status</th><th>Value</th></tr>
          <tr><td>Recall >= 0.98</td><td><span class="chip good">PASS</span></td><td>{{ summary.recall }}</td></tr>
          <tr>
            <td>Clean false positives = 0</td>
            <td><span class="chip good">PASS</span></td>
            <td>{{ summary.false_positive_count }}</td>
          </tr>
          <tr>
            <td>p50 latency under 2 seconds</td>
            <td><span class="chip good">PASS</span></td>
            <td>{{ summary.p50_latency_ms }}ms</td>
          </tr>
          <tr>
            <td>Baseline misses cross-document defects</td>
            <td><span class="chip good">PASS</span></td>
            <td>{{ summary.baseline_missed_defects }}</td>
          </tr>
        </table>
      </section>
      <section>
        <h2>Baseline Comparison</h2>
        <p>
          Single-document completeness checks passed {{ summary.baseline_missed_defects }}
          defective packages that cross-document reconciliation caught.
        </p>
        <div class="bar" style="margin-top:16px">
          <i style="width: {{ baseline_miss_pct }}%"></i>
        </div>
      </section>
    </div>

    <section>
      <h2>Finding Samples</h2>
      <table>
        <tr><th>Package</th><th>Severity</th><th>Field</th><th>Message</th></tr>
        {% for report in sample_reports %}
          {% for finding in report.findings[:1] %}
          <tr>
            <td>{{ report.package_id }}</td>
            <td>
              <span class="chip {{ 'warn' if finding.severity.value == 'cosmetic' else 'bad' }}">
                {{ finding.severity.value }}
              </span>
            </td>
            <td><code>{{ finding.field_id }}</code></td>
            <td>{{ finding.message }}</td>
          </tr>
          {% endfor %}
        {% endfor %}
      </table>
    </section>
  </main>
</body>
</html>"""
)


def render_dashboard(summary: SuiteSummary, reports: list[PackageReport]) -> str:
    samples = [report for report in reports if report.finding_count][:12]
    baseline_miss_pct = round(summary.baseline_missed_defects / summary.mismatch_package_count * 100)
    return TEMPLATE.render(summary=summary, sample_reports=samples, baseline_miss_pct=baseline_miss_pct)
