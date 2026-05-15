# testops-reporting-pipeline

CI-integrated pipeline that collects JUnit XML test results, detects flaky
tests, computes trend data across runs, and generates a self-contained HTML
dashboard. Designed to run as a post-test workflow step and publish to GitHub
Pages.

No external dashboarding tool required. The report is a single HTML file.

---

## Features

- JUnit XML parsing — compatible with pytest, NUnit, MSTest, and any
  standard JUnit-format runner
- Recursive directory collection (processes multiple XML files per run)
- Flaky test detection: identifies tests that both pass and fail across runs,
  with configurable failure rate threshold
- Trend analysis: pass rate, failure count, and duration over time
- Single-file HTML dashboard with Chart.js trend graph, flaky test table,
  and latest-run failure list
- GitHub Actions workflow: triggers after test runs, publishes to GitHub Pages
- Pytest-based tests for the collector and analyzer modules

---

## Architecture

```
testops-reporting-pipeline/
├── .github/workflows/
│   └── report-pipeline.yml     # Triggered after test workflows complete
├── pipeline/
│   ├── models.py               # Typed dataclasses: TestCase, RunRecord, FlakyTest, etc.
│   ├── collector.py            # JUnit XML parser → RunRecord objects
│   ├── analyzer.py             # Flaky detection, trend computation, summary stats
│   └── reporter.py             # HTML report generator
├── tests/
│   └── test_pipeline.py        # Tests for collector and analyzer
├── main.py                     # CLI entry point
└── requirements.txt
```

Data flows in one direction: XML files → RunRecords → ReportData → HTML.
Each stage is independently testable and has no side effects outside its
defined output.

---

## Requirements

- Python 3.10+
- Test runner that produces JUnit XML output (pytest, NUnit, MSTest)

---

## Setup

```bash
git clone https://github.com/ac0z/testops-reporting-pipeline
cd testops-reporting-pipeline
pip install -r requirements.txt
```

---

## Usage

```bash
# Single XML file
python main.py --results results.xml --output reports/dashboard.html

# Directory of XML files
python main.py --results results/ --output reports/dashboard.html

# Custom flaky threshold (20% failure rate)
python main.py --results results/ --output reports/dashboard.html --flaky-threshold 0.20
```

---

## Flaky Test Detection

A test is marked as flaky when:
- It has appeared in at least 2 runs
- Its failure rate is above the threshold (default 15%)
- Its failure rate is below 100% (consistently failing tests are not flaky)

The failure rate threshold is configurable via `--flaky-threshold`.

---

## CI Integration

The included GitHub Actions workflow triggers after any test workflow completes,
downloads XML result artifacts, runs the pipeline, and publishes the dashboard.

To use it:
1. Ensure your test workflows produce JUnit XML artifacts named `allure-*`
2. The reporting workflow will automatically run after them
3. The dashboard is published to `gh-pages` branch under `/testops/`

---

## Running Tests

```bash
pytest tests/ -v
```

---

## License

MIT
