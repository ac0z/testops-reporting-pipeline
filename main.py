"""
CLI entry point for the TestOps reporting pipeline.

Usage:
    python main.py --results path/to/xml/dir --output reports/dashboard.html
    python main.py --results results.xml --output reports/dashboard.html --flaky-threshold 0.20
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from pipeline.collector import ResultCollector
from pipeline.analyzer import ResultAnalyzer
from pipeline.reporter import HtmlReporter
from pipeline.models import ReportData


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="TestOps reporting pipeline: collect → analyze → report"
    )
    parser.add_argument(
        "--results",
        required=True,
        help="Path to JUnit XML file or directory containing XML files",
    )
    parser.add_argument(
        "--output",
        default="reports/dashboard.html",
        help="Output path for the HTML report (default: reports/dashboard.html)",
    )
    parser.add_argument(
        "--flaky-threshold",
        type=float,
        default=0.15,
        help="Failure rate above which a test is considered flaky (default: 0.15 = 15%%)",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    print(f"[Pipeline] Source : {args.results}")
    print(f"[Pipeline] Output : {args.output}")

    # Stage 1: Collect
    print("\n[1/3] Collecting results...")
    collector = ResultCollector()
    records = collector.collect(args.results)
    print(f"  Collected {len(records)} run record(s).")

    if not records:
        print("No results found. Check the --results path.", file=sys.stderr)
        sys.exit(1)

    # Stage 2: Analyze
    print("\n[2/3] Analyzing...")
    analyzer = ResultAnalyzer(flaky_threshold=args.flaky_threshold)
    flaky_tests = analyzer.detect_flaky_tests(records)
    trend       = analyzer.compute_trend(records)
    summary     = analyzer.compute_summary(records)

    print(f"  Flaky tests detected : {len(flaky_tests)}")
    print(f"  Trend points         : {len(trend)}")
    print(f"  Latest pass rate     : {summary.get('latest_pass_rate')}%")

    # Stage 3: Report
    print("\n[3/3] Generating report...")
    report_data = ReportData(
        generated_at=datetime.now(),
        run_records=records,
        flaky_tests=flaky_tests,
        trend=trend,
        summary=summary,
    )

    reporter = HtmlReporter()
    output_path = reporter.generate(report_data, args.output)

    print(f"\n  Report ready: {output_path}")


if __name__ == "__main__":
    main()
