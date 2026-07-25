"""L0 tests for the expense-side coverage definition.

The eval suite `coverage_definition` pins this against recorded Phase-0 rows;
these tests pin the properties that make that comparison meaningful — chiefly
that coverage is NOT clamped and that the two constructors agree.
"""

from decimal import Decimal
from pathlib import Path

import pytest

from attest.core.coverage import (
    EXPENSE_EXCLUDED_CATEGORIES,
    CategoryCoverage,
    CoverageBreakdown,
    is_expense_side,
    normalize_category,
)
from attest.flightdeck.coveragegrader import fixture_totals, load_breakdown

FIXTURE = Path(__file__).resolve().parents[1] / "evals" / "fixtures" / (
    "kill_test_fy2026_coverage.yaml"
)


def test_normalization_matches_the_kill_test() -> None:
    """Phase 1a must normalise identically or its numbers are not comparable to
    the figures the kill test passed on."""
    assert normalize_category("  capital   contracts ") == "CAPITAL CONTRACTS"
    assert normalize_category("Trust & Agency") == "TRUST & AGENCY"


def test_excluded_categories_are_routed_out_not_dropped() -> None:
    assert EXPENSE_EXCLUDED_CATEGORIES == {"CAPITAL CONTRACTS", "TRUST & AGENCY"}
    assert not is_expense_side("capital contracts")
    assert is_expense_side("PAYROLL")


def test_coverage_is_not_clamped_above_one() -> None:
    """Dollar-weighted coverage with negative (refund) amounts in unlinked rows
    genuinely exceeds 100%. Clamping would hide the artifact the audit page
    exists to disclose. Eval case cov-others-over-100-not-clamped guards the
    same property from the case side."""
    c = CategoryCoverage.from_rate("OTHERS", Decimal(1000), Decimal("1.008"))
    assert c.coverage == Decimal("1.008")


def test_zero_dollar_category_does_not_divide_by_zero() -> None:
    assert CategoryCoverage("EMPTY", Decimal(0), Decimal(0)).coverage == Decimal(0)


def test_from_rows_and_from_categories_agree() -> None:
    """The constructor Phase 1a will use (raw rows) must produce the same
    aggregates as the one the eval fixture uses (recorded per-category rows)."""
    rows = [
        ("PAYROLL", Decimal(600), True),
        ("PAYROLL", Decimal(400), False),
        ("CAPITAL CONTRACTS", Decimal(5000), False),
    ]
    from_rows = CoverageBreakdown.from_rows("846", "2026", rows)
    from_categories = CoverageBreakdown.from_categories(
        "846",
        "2026",
        [
            CategoryCoverage("PAYROLL", Decimal(600), Decimal(1000)),
            CategoryCoverage("CAPITAL CONTRACTS", Decimal(0), Decimal(5000)),
        ],
    )
    assert from_rows.expense_side_coverage == from_categories.expense_side_coverage
    assert from_rows.excluded_dollars == from_categories.excluded_dollars == Decimal(5000)


def test_capital_is_excluded_from_the_verdict_grain() -> None:
    """The whole Phase-0 finding in one assertion: Parks' headline coverage is
    dragged down by capital, and the expense-side grain is what the verdict was
    ever measured on."""
    b = load_breakdown(FIXTURE, "846")
    whole_agency = b.by_category
    linked = sum((c.linked_dollars for c in whole_agency), Decimal(0))
    naive = linked / b.total_dollars
    assert naive < Decimal("0.55")  # the misleading 51.7%-style number
    assert b.expense_side_coverage > Decimal("0.99")


@pytest.mark.parametrize("agency", ["846", "056"])
def test_fixture_rows_sum_to_the_REPORTED_agency_total(agency: str) -> None:
    """Category exhaustiveness, anchored to the report's OWN printed total rather
    than to a constant transcribed from the rows.

    The distinction is the whole point: asserting the rows equal a hardcoded sum
    of themselves passes even if a category is dropped and the constant updated
    in the same edit. `reported_total_dollars` in the fixture comes from a
    different line of the report ("total $1,247,876,294") than the per-category
    breakdown, so it is an independent witness. $2 of slack absorbs display
    rounding — Parks' rows sum to $1,247,876,295 against a printed
    $1,247,876,294; NYPD is exact."""
    entry = next(a for a in fixture_totals(FIXTURE)["agencies"] if a["agency_code"] == agency)
    reported = Decimal(str(entry["reported_total_dollars"]))
    derived = load_breakdown(FIXTURE, agency).total_dollars
    assert abs(derived - reported) <= Decimal(2), (
        f"agency {agency}: category rows sum to {derived} but the report printed "
        f"{reported} — a category row was probably dropped"
    )


def test_normalize_rejects_missing_category_loudly() -> None:
    """kill_test.py buckets a null spending_category as "(none)". With ~100
    agencies in Phase 1a, null and blank categories will exist, and a blank
    normalises to "" which is silently expense-side — it would land in the
    denominator of the verdict figure without anyone choosing that."""
    with pytest.raises(TypeError):
        normalize_category(None)  # type: ignore[arg-type]
    assert normalize_category("   ") == ""
    assert is_expense_side(""), (
        "blank categories currently count as expense-side; Phase 1a must decide this "
        "deliberately rather than inherit it"
    )


def test_parks_recorded_rows_do_not_reproduce_the_reported_98_9() -> None:
    """The open item, pinned as a test so it cannot be quietly forgotten.

    phase0/kill_test_report.md prose says ~98.9% expense-side for Parks; the
    per-category rows it prints derive 99.13%. NYPD reconciles exactly, which
    isolates Parks as the anomaly rather than the method. If Phase 1a resolves
    this from real data, THIS test is the one that should change — deliberately,
    with the addendum updated in the same diff."""
    parks = load_breakdown(FIXTURE, "846").expense_side_coverage
    assert abs(parks - Decimal("0.9913")) < Decimal("0.0001")
    assert abs(parks - Decimal("0.989")) > Decimal("0.002")

    nypd = load_breakdown(FIXTURE, "056").expense_side_coverage
    assert abs(nypd - Decimal("0.998")) < Decimal("0.001")
