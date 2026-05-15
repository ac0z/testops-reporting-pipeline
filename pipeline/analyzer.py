"""
Analyzer: detect flaky tests and compute trend data from multiple run records.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from pipeline.models import (
    FlakyTest,
    RunRecord,
    TestStatus,
    TrendPoint,
)


class ResultAnalyzer:
    """
    Analyzes a list of RunRecord objects to produce:
    - Flaky test detection (tests that both pass and fail across runs)
    - Trend data (pass rate, failure count, duration over time)
    """

    def __init__(self, flaky_threshold: float = 0.15) -> None:
        """
        Args:
            flaky_threshold: A test is considered flaky if its failure rate
                             is above this value but below 1.0. Default: 15%.
        """
        self.flaky_threshold = flaky_threshold

    def detect_flaky_tests(self, records: list[RunRecord]) -> list[FlakyTest]:
        """
        Identify tests that have both passing and failing runs.
        A test with a 100% failure rate is a consistently failing test,
        not a flaky test.

        Returns a list of FlakyTest objects sorted by failure rate descending.
        """
        # key: (classname, name) -> {pass_count, fail_count, errors}
        stats: dict[tuple, dict] = defaultdict(
            lambda: {"pass_count": 0, "fail_count": 0, "errors": []}
        )

        for record in records:
            for suite in record.suites:
                for tc in suite.test_cases:
                    key = (tc.classname, tc.name, tc.suite)
                    if tc.status == TestStatus.PASSED:
                        stats[key]["pass_count"] += 1
                    elif tc.status in (TestStatus.FAILED, TestStatus.ERROR):
                        stats[key]["fail_count"] += 1
                        if tc.error_message:
                            stats[key]["errors"].append(tc.error_message[:200])

        flaky = []
        for (classname, name, suite), s in stats.items():
            total = s["pass_count"] + s["fail_count"]
            if total < 2:
                continue
            failure_rate = s["fail_count"] / total
            if self.flaky_threshold < failure_rate < 1.0:
                flaky.append(FlakyTest(
                    name=name,
                    classname=classname,
                    suite=suite,
                    failure_count=s["fail_count"],
                    pass_count=s["pass_count"],
                    total_runs=total,
                    failure_rate=round(failure_rate * 100, 1),
                    recent_errors=s["errors"][-3:],
                ))

        return sorted(flaky, key=lambda f: f.failure_rate, reverse=True)

    def compute_trend(self, records: list[RunRecord]) -> list[TrendPoint]:
        """
        Produce a time-ordered trend series from run records.
        """
        points = []
        for record in sorted(records, key=lambda r: r.collected_at):
            points.append(TrendPoint(
                run_id=record.run_id,
                timestamp=record.collected_at,
                pass_rate=record.pass_rate,
                total_tests=record.total_tests,
                failed=record.total_failed,
                duration_seconds=record.total_duration,
            ))
        return points

    def compute_summary(self, records: list[RunRecord]) -> dict:
        """
        Compute aggregate summary statistics across all runs.
        """
        if not records:
            return {}

        latest = sorted(records, key=lambda r: r.collected_at)[-1]
        all_pass_rates = [r.pass_rate for r in records]

        return {
            "total_runs": len(records),
            "latest_run_id": latest.run_id,
            "latest_pass_rate": latest.pass_rate,
            "latest_total_tests": latest.total_tests,
            "latest_failed": latest.total_failed,
            "avg_pass_rate": round(sum(all_pass_rates) / len(all_pass_rates), 2),
            "min_pass_rate": round(min(all_pass_rates), 2),
            "max_pass_rate": round(max(all_pass_rates), 2),
            "generated_at": datetime.now().isoformat(),
        }
