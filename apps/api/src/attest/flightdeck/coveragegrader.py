"""Grader for `coverage_definition` cases — the first eval cases in this repo
built on measured data rather than strings we invented.

The fixture holds the per-category rows recorded by the Phase-0 kill test
(`phase0/kill_test_report.md` Run 2). The grader rebuilds a `CoverageBreakdown`
from those rows and asserts that `attest.core.coverage` reproduces the headline
figures from the breakdown alone. Phase 1a's fact-store SQL will produce the
same `CategoryCoverage` rows and feed the same functions, so the two are
comparable by construction — which is the whole point, since the alternative is
a rewrite that normalises differently and silently stops being comparable to the
number the kill test passed on.

What this does NOT test, stated plainly so nobody mistakes its scope: it does
not prove Phase 1a re-derives the same per-category dollars from raw source
rows. That is a separate `recorded` case against a corpus snapshot, and it is
Phase 1a's job.
"""

from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml

from attest.core.coverage import CategoryCoverage, CoverageBreakdown
from attest.flightdeck.evalschema import (
    AnyCase,
    CoverageDefinitionCase,
    Grade,
    GradeContext,
    Status,
)


def load_breakdown(fixture_path: Path, agency: str) -> CoverageBreakdown:
    doc = yaml.safe_load(fixture_path.read_text())
    for entry in doc["agencies"]:
        if str(entry["agency_code"]) != agency:
            continue
        return CoverageBreakdown.from_categories(
            agency_code=str(entry["agency_code"]),
            fiscal_year=str(doc["fiscal_year"]),
            categories=[
                CategoryCoverage.from_rate(
                    category=row["category"],
                    total_dollars=Decimal(str(row["total_dollars"])),
                    rate=Decimal(str(row["coverage"])),
                )
                for row in entry["categories"]
            ],
        )
    raise KeyError(f"agency {agency!r} not in fixture {fixture_path.name}")


def _actual(case: CoverageDefinitionCase, breakdown: CoverageBreakdown) -> Decimal:
    if case.assertion == "expense_side_coverage":
        return breakdown.expense_side_coverage
    if case.assertion == "excluded_dollars":
        return breakdown.excluded_dollars
    if case.assertion == "category_coverage":
        if case.category is None:
            raise ValueError("assertion=category_coverage requires `category`")
        found = breakdown.category(case.category)
        if found is None:
            raise KeyError(f"category {case.category!r} absent from breakdown")
        return found.coverage
    raise ValueError(f"unknown assertion {case.assertion!r}")


def grade_coverage_definition(case: AnyCase, ctx: GradeContext) -> Grade:
    assert isinstance(case, CoverageDefinitionCase)
    breakdown = load_breakdown(ctx.cases_dir / case.fixture, case.agency)
    actual = _actual(case, breakdown)
    expected, tolerance = Decimal(case.expect), Decimal(case.tolerance)
    delta = abs(actual - expected)
    ok = delta <= tolerance
    return Grade(
        Status.PASS if ok else Status.FAIL,
        1.0 if ok else 0.0,
        f"{case.assertion}: expected={expected} actual={actual} "
        f"delta={delta} tolerance={tolerance}",
    )


def fixture_totals(fixture_path: Path) -> dict[str, Any]:
    """The raw fixture document, for callers that need the recorded agency
    totals rather than a derived breakdown."""
    loaded: dict[str, Any] = yaml.safe_load(fixture_path.read_text())
    return loaded
