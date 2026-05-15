"""
Data models for the TestOps reporting pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class TestStatus(str, Enum):
    PASSED  = "passed"
    FAILED  = "failed"
    SKIPPED = "skipped"
    ERROR   = "error"


@dataclass
class TestCase:
    name: str
    classname: str
    status: TestStatus
    duration_seconds: float
    error_message: str | None = None
    error_type: str | None = None
    suite: str = ""
    file: str = ""
    timestamp: datetime | None = None


@dataclass
class TestSuite:
    name: str
    total: int
    passed: int
    failed: int
    skipped: int
    errors: int
    duration_seconds: float
    timestamp: datetime
    test_cases: list[TestCase] = field(default_factory=list)
    source_file: str = ""

    @property
    def pass_rate(self) -> float:
        if self.total == 0:
            return 0.0
        return round(self.passed / self.total * 100, 2)


@dataclass
class RunRecord:
    run_id: str
    source: str
    collected_at: datetime
    suites: list[TestSuite] = field(default_factory=list)

    @property
    def total_tests(self) -> int:
        return sum(s.total for s in self.suites)

    @property
    def total_passed(self) -> int:
        return sum(s.passed for s in self.suites)

    @property
    def total_failed(self) -> int:
        return sum(s.failed for s in self.suites)

    @property
    def total_duration(self) -> float:
        return round(sum(s.duration_seconds for s in self.suites), 3)

    @property
    def pass_rate(self) -> float:
        if self.total_tests == 0:
            return 0.0
        return round(self.total_passed / self.total_tests * 100, 2)


@dataclass
class FlakyTest:
    name: str
    classname: str
    suite: str
    failure_count: int
    pass_count: int
    total_runs: int
    failure_rate: float
    recent_errors: list[str] = field(default_factory=list)


@dataclass
class TrendPoint:
    run_id: str
    timestamp: datetime
    pass_rate: float
    total_tests: int
    failed: int
    duration_seconds: float


@dataclass
class ReportData:
    generated_at: datetime
    run_records: list[RunRecord]
    flaky_tests: list[FlakyTest]
    trend: list[TrendPoint]
    summary: dict[str, Any] = field(default_factory=dict)
