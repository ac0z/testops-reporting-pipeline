"""
Collector: parse JUnit XML test result files into RunRecord objects.

Accepts a directory of JUnit XML files or a single file path.
Compatible with output from pytest, NUnit, MSTest, and any runner
that produces standard JUnit XML.
"""

from __future__ import annotations

import os
import uuid
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET

from pipeline.models import RunRecord, TestCase, TestStatus, TestSuite


class ResultCollector:
    """
    Parses JUnit XML files and produces a list of RunRecord objects.
    One RunRecord per XML file.
    """

    def collect(self, source: str) -> list[RunRecord]:
        """
        Collect results from a file or directory.

        Args:
            source: Path to a JUnit XML file, or a directory containing
                    one or more XML files (searched recursively).

        Returns:
            List of RunRecord objects, one per XML file processed.
        """
        paths = self._resolve_paths(source)
        if not paths:
            raise FileNotFoundError(
                f"No XML files found at: {source}"
            )

        records = []
        for path in paths:
            try:
                record = self._parse_file(path)
                records.append(record)
            except Exception as exc:
                print(f"[Collector] Warning: could not parse {path}: {exc}")

        return records

    def _resolve_paths(self, source: str) -> list[Path]:
        p = Path(source)
        if p.is_file() and p.suffix == ".xml":
            return [p]
        if p.is_dir():
            return sorted(p.rglob("*.xml"))
        return []

    def _parse_file(self, path: Path) -> RunRecord:
        tree = ET.parse(path)
        root = tree.getroot()

        suites = []
        # Handle both <testsuites> wrapper and direct <testsuite> root
        suite_elements = (
            root.findall("testsuite")
            if root.tag == "testsuites"
            else [root]
        )

        for suite_el in suite_elements:
            suite = self._parse_suite(suite_el, str(path))
            suites.append(suite)

        return RunRecord(
            run_id=uuid.uuid4().hex[:8],
            source=str(path),
            collected_at=datetime.now(),
            suites=suites,
        )

    def _parse_suite(self, el: ET.Element, source_file: str) -> TestSuite:
        def attr_int(name: str) -> int:
            return int(el.get(name, "0") or "0")

        def attr_float(name: str) -> float:
            return float(el.get(name, "0") or "0")

        timestamp_str = el.get("timestamp", "")
        try:
            timestamp = datetime.fromisoformat(timestamp_str) if timestamp_str else datetime.now()
        except ValueError:
            timestamp = datetime.now()

        test_cases = []
        for tc_el in el.findall("testcase"):
            test_cases.append(self._parse_testcase(tc_el, el.get("name", "")))

        return TestSuite(
            name=el.get("name", "unknown"),
            total=attr_int("tests"),
            passed=max(0, attr_int("tests") - attr_int("failures") - attr_int("errors") - attr_int("skipped")),
            failed=attr_int("failures"),
            skipped=attr_int("skipped"),
            errors=attr_int("errors"),
            duration_seconds=attr_float("time"),
            timestamp=timestamp,
            test_cases=test_cases,
            source_file=source_file,
        )

    @staticmethod
    def _parse_testcase(el: ET.Element, suite_name: str) -> TestCase:
        failure_el = el.find("failure")
        error_el = el.find("error")
        skipped_el = el.find("skipped")

        if failure_el is not None:
            status = TestStatus.FAILED
            error_message = failure_el.text or failure_el.get("message", "")
            error_type = failure_el.get("type", "")
        elif error_el is not None:
            status = TestStatus.ERROR
            error_message = error_el.text or error_el.get("message", "")
            error_type = error_el.get("type", "")
        elif skipped_el is not None:
            status = TestStatus.SKIPPED
            error_message = None
            error_type = None
        else:
            status = TestStatus.PASSED
            error_message = None
            error_type = None

        return TestCase(
            name=el.get("name", "unknown"),
            classname=el.get("classname", ""),
            status=status,
            duration_seconds=float(el.get("time", "0") or "0"),
            error_message=error_message,
            error_type=error_type,
            suite=suite_name,
        )
