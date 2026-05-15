"""
Tests for the collector and analyzer modules.
Uses sample JUnit XML strings to avoid filesystem dependencies.
"""

from __future__ import annotations

import tempfile
import textwrap
from datetime import datetime
from pathlib import Path

import pytest

from pipeline.collector import ResultCollector
from pipeline.analyzer import ResultAnalyzer
from pipeline.models import TestStatus


SAMPLE_XML = textwrap.dedent("""\
    <?xml version="1.0" encoding="UTF-8"?>
    <testsuites>
      <testsuite name="TestLogin" tests="4" failures="1" errors="0" skipped="1" time="3.5"
                 timestamp="2025-05-15T10:00:00">
        <testcase classname="tests.test_login.TestLogin" name="test_valid_login"    time="0.9"/>
        <testcase classname="tests.test_login.TestLogin" name="test_invalid_login"  time="0.7"/>
        <testcase classname="tests.test_login.TestLogin" name="test_logout"         time="0.4">
          <failure type="AssertionError" message="Expected redirect to /dashboard">
            AssertionError: Expected redirect to /dashboard, got /login
          </failure>
        </testcase>
        <testcase classname="tests.test_login.TestLogin" name="test_mfa_flow"       time="0.0">
          <skipped/>
        </testcase>
      </testsuite>
    </testsuites>
""")


def write_xml(content: str, path: Path) -> None:
    path.write_text(content, encoding="utf-8")


class TestResultCollector:
    def test_parses_valid_xml(self, tmp_path):
        xml_path = tmp_path / "results.xml"
        write_xml(SAMPLE_XML, xml_path)

        records = ResultCollector().collect(str(xml_path))

        assert len(records) == 1
        record = records[0]
        assert record.total_tests == 4
        assert record.total_passed == 2
        assert record.total_failed == 1

    def test_collects_directory(self, tmp_path):
        for i in range(3):
            write_xml(SAMPLE_XML, tmp_path / f"results_{i}.xml")

        records = ResultCollector().collect(str(tmp_path))
        assert len(records) == 3

    def test_identifies_failed_test(self, tmp_path):
        xml_path = tmp_path / "results.xml"
        write_xml(SAMPLE_XML, xml_path)

        records = ResultCollector().collect(str(xml_path))
        all_cases = [tc for r in records for s in r.suites for tc in s.test_cases]
        failed = [tc for tc in all_cases if tc.status == TestStatus.FAILED]

        assert len(failed) == 1
        assert failed[0].name == "test_logout"

    def test_identifies_skipped_test(self, tmp_path):
        xml_path = tmp_path / "results.xml"
        write_xml(SAMPLE_XML, xml_path)

        records = ResultCollector().collect(str(xml_path))
        all_cases = [tc for r in records for s in r.suites for tc in s.test_cases]
        skipped = [tc for tc in all_cases if tc.status == TestStatus.SKIPPED]

        assert len(skipped) == 1

    def test_raises_on_missing_path(self):
        with pytest.raises(FileNotFoundError):
            ResultCollector().collect("/nonexistent/path/results.xml")


class TestResultAnalyzer:
    def _make_records(self, tmp_path, outcomes: list[str]) -> list:
        """Create one XML file per outcome string ('pass' or 'fail')."""
        collector = ResultCollector()
        records = []
        for i, outcome in enumerate(outcomes):
            xml = textwrap.dedent(f"""\
                <?xml version="1.0"?>
                <testsuites>
                  <testsuite name="Suite" tests="1" failures="{1 if outcome=='fail' else 0}" errors="0" skipped="0" time="1.0"
                             timestamp="2025-05-{str(i+1).zfill(2)}T10:00:00">
                    <testcase classname="tests.TestFoo" name="test_bar" time="1.0">
                      {"<failure type='AssertionError' message='failed'>err</failure>" if outcome=='fail' else ""}
                    </testcase>
                  </testsuite>
                </testsuites>
            """)
            p = tmp_path / f"run_{i}.xml"
            p.write_text(xml, encoding="utf-8")
            records.extend(collector.collect(str(p)))
        return records

    def test_detects_flaky_test(self, tmp_path):
        records = self._make_records(tmp_path, ["pass", "fail", "pass", "fail", "pass"])
        analyzer = ResultAnalyzer(flaky_threshold=0.10)
        flaky = analyzer.detect_flaky_tests(records)
        assert len(flaky) == 1
        assert flaky[0].name == "test_bar"

    def test_no_flaky_if_always_fails(self, tmp_path):
        records = self._make_records(tmp_path, ["fail", "fail", "fail"])
        flaky = ResultAnalyzer().detect_flaky_tests(records)
        assert len(flaky) == 0

    def test_trend_is_time_ordered(self, tmp_path):
        records = self._make_records(tmp_path, ["pass", "fail", "pass"])
        trend = ResultAnalyzer().compute_trend(records)
        timestamps = [p.timestamp for p in trend]
        assert timestamps == sorted(timestamps)

    def test_summary_has_required_keys(self, tmp_path):
        records = self._make_records(tmp_path, ["pass", "fail"])
        summary = ResultAnalyzer().compute_summary(records)
        for key in ("total_runs", "latest_pass_rate", "avg_pass_rate"):
            assert key in summary
