"""
Reporter: generate an HTML dashboard from ReportData.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

from pipeline.models import ReportData


class HtmlReporter:
    """
    Generates a self-contained HTML report file from a ReportData object.
    No external CSS or JS dependencies — the report is a single file.
    """

    def generate(self, data: ReportData, output_path: str) -> str:
        """
        Generate the HTML report and write it to output_path.
        Returns the full path of the generated file.
        """
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        html = self._render(data)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html)

        print(f"[Reporter] Report written: {output_path}")
        return output_path

    def _render(self, data: ReportData) -> str:
        summary = data.summary
        trend_labels = [p.timestamp.strftime("%m/%d %H:%M") for p in data.trend]
        trend_pass   = [p.pass_rate for p in data.trend]
        trend_failed = [p.failed for p in data.trend]

        flaky_rows = ""
        for ft in data.flaky_tests[:20]:
            flaky_rows += f"""
            <tr>
                <td>{ft.classname}.{ft.name}</td>
                <td>{ft.suite}</td>
                <td>{ft.failure_count}/{ft.total_runs}</td>
                <td class="{'warn' if ft.failure_rate < 50 else 'fail'}">{ft.failure_rate}%</td>
            </tr>"""

        failed_rows = ""
        for record in data.run_records[-1:]:
            for suite in record.suites:
                for tc in suite.test_cases:
                    if tc.status.value in ("failed", "error"):
                        msg = (tc.error_message or "")[:120].replace("<", "&lt;").replace(">", "&gt;")
                        failed_rows += f"""
                        <tr>
                            <td>{tc.classname}.{tc.name}</td>
                            <td>{suite.name}</td>
                            <td class="fail">{tc.status.value}</td>
                            <td><code>{msg}</code></td>
                        </tr>"""

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>TestOps Report — {data.generated_at.strftime("%Y-%m-%d %H:%M")}</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
          background: #0f1117; color: #e2e8f0; font-size: 14px; }}
  .container {{ max-width: 1200px; margin: 0 auto; padding: 24px 16px; }}
  h1 {{ font-size: 20px; font-weight: 600; color: #f8fafc; margin-bottom: 4px; }}
  .subtitle {{ color: #64748b; font-size: 12px; margin-bottom: 32px; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
            gap: 16px; margin-bottom: 32px; }}
  .card {{ background: #1e2532; border-radius: 8px; padding: 20px; border: 1px solid #2d3748; }}
  .card-label {{ font-size: 11px; color: #64748b; text-transform: uppercase;
                 letter-spacing: 0.05em; margin-bottom: 8px; }}
  .card-value {{ font-size: 28px; font-weight: 700; }}
  .pass {{ color: #34d399; }} .fail {{ color: #f87171; }}
  .warn {{ color: #fbbf24; }} .skip {{ color: #94a3b8; }}
  .section {{ background: #1e2532; border-radius: 8px; padding: 20px;
              border: 1px solid #2d3748; margin-bottom: 24px; }}
  .section-title {{ font-size: 13px; font-weight: 600; color: #cbd5e1;
                    text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 16px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th {{ text-align: left; padding: 8px 12px; color: #64748b;
        border-bottom: 1px solid #2d3748; font-weight: 500; }}
  td {{ padding: 8px 12px; border-bottom: 1px solid #1a2030; color: #cbd5e1; }}
  tr:last-child td {{ border-bottom: none; }}
  code {{ font-family: "Fira Code", monospace; font-size: 11px;
          background: #0f1117; padding: 2px 6px; border-radius: 3px; color: #a5b4fc; }}
  .chart-wrap {{ height: 220px; position: relative; }}
</style>
</head>
<body>
<div class="container">
  <h1>TestOps Dashboard</h1>
  <p class="subtitle">Generated {data.generated_at.strftime("%Y-%m-%d %H:%M:%S")} &mdash;
     {summary.get("total_runs", 0)} run(s) analyzed</p>

  <div class="cards">
    <div class="card">
      <div class="card-label">Latest Pass Rate</div>
      <div class="card-value {'pass' if summary.get('latest_pass_rate',0) >= 90 else 'warn' if summary.get('latest_pass_rate',0) >= 70 else 'fail'}">
        {summary.get("latest_pass_rate", 0)}%
      </div>
    </div>
    <div class="card">
      <div class="card-label">Total Tests</div>
      <div class="card-value">{summary.get("latest_total_tests", 0)}</div>
    </div>
    <div class="card">
      <div class="card-label">Failures</div>
      <div class="card-value fail">{summary.get("latest_failed", 0)}</div>
    </div>
    <div class="card">
      <div class="card-label">Flaky Tests</div>
      <div class="card-value warn">{len(data.flaky_tests)}</div>
    </div>
    <div class="card">
      <div class="card-label">Avg Pass Rate</div>
      <div class="card-value">{summary.get("avg_pass_rate", 0)}%</div>
    </div>
  </div>

  <div class="section">
    <div class="section-title">Pass Rate Trend</div>
    <div class="chart-wrap">
      <canvas id="trendChart"></canvas>
    </div>
  </div>

  <div class="section">
    <div class="section-title">Flaky Tests ({len(data.flaky_tests)} detected)</div>
    {"<p style='color:#64748b'>No flaky tests detected.</p>" if not data.flaky_tests else f'''
    <table>
      <tr><th>Test</th><th>Suite</th><th>Failures / Runs</th><th>Failure Rate</th></tr>
      {flaky_rows}
    </table>'''}
  </div>

  <div class="section">
    <div class="section-title">Latest Run — Failures</div>
    {"<p style='color:#64748b'>No failures in the latest run.</p>" if not failed_rows else f'''
    <table>
      <tr><th>Test</th><th>Suite</th><th>Status</th><th>Error</th></tr>
      {failed_rows}
    </table>'''}
  </div>
</div>

<script>
  const ctx = document.getElementById("trendChart").getContext("2d");
  new Chart(ctx, {{
    type: "line",
    data: {{
      labels: {json.dumps(trend_labels)},
      datasets: [
        {{
          label: "Pass Rate %",
          data: {json.dumps(trend_pass)},
          borderColor: "#34d399",
          backgroundColor: "rgba(52,211,153,0.1)",
          tension: 0.3,
          fill: true,
          yAxisID: "y",
        }},
        {{
          label: "Failures",
          data: {json.dumps(trend_failed)},
          borderColor: "#f87171",
          backgroundColor: "rgba(248,113,113,0.1)",
          tension: 0.3,
          fill: false,
          yAxisID: "y1",
        }}
      ]
    }},
    options: {{
      responsive: true,
      maintainAspectRatio: false,
      plugins: {{ legend: {{ labels: {{ color: "#94a3b8" }} }} }},
      scales: {{
        x:  {{ ticks: {{ color: "#64748b" }}, grid: {{ color: "#1e2532" }} }},
        y:  {{ position: "left",  min: 0, max: 100,
               ticks: {{ color: "#94a3b8" }}, grid: {{ color: "#2d3748" }},
               title: {{ display: true, text: "Pass Rate %", color: "#64748b" }} }},
        y1: {{ position: "right", min: 0,
               ticks: {{ color: "#94a3b8" }}, grid: {{ drawOnChartArea: false }},
               title: {{ display: true, text: "Failures", color: "#64748b" }} }}
      }}
    }}
  }});
</script>
</body>
</html>"""
