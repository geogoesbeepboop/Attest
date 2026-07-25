"""Expense-side coverage: the definition, owned as library code.

Phase 0's kill test computed this inside a throwaway script
(`phase0/kill_test.py::linkage`) and the only surviving record of its output is
`phase0/kill_test_report.md`. That is a problem for Phase 1a: when the rollup is
rewritten as fact-store SQL, nothing would stop it from normalising differently
and silently ceasing to be comparable to the number the kill test passed on.
This module is that guard. The eval suite `coverage_definition` pins it against
the recorded Run-2 rows; Phase 1a feeds the same functions from the fact store.

It lives in `core`, not `flightdeck`, because product code calls it: the locked
Phase-0 decision is that capital spend is routed out of expense flux and
surfaced explicitly on the audit page ("$597.8M capital — tracked against the
capital plan, not the expense budget"), which is a product view. The API must
not import the eval layer to render it.

Money is Decimal. The kill test used float; for a product whose thesis is
auditable arithmetic, that is not a detail worth inheriting.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Self

_WHITESPACE = re.compile(r"\s+")


def normalize_category(name: str) -> str:
    """The normalisation the 98.9%/99.8% figures were measured under
    (`phase0/kill_test.py::norm`). Phase 1a must use this exact function, or its
    coverage numbers are not comparable to the kill test's."""
    return _WHITESPACE.sub(" ", name).strip().upper()


EXPENSE_EXCLUDED_CATEGORIES: frozenset[str] = frozenset(
    {
        # Maps to the capital plan by design, not the expense budget. Routed out
        # of expense flux, never silently dropped — see the audit-page decision
        # in phase0/kill_test_report.md.
        "CAPITAL CONTRACTS",
        # Pass-through custodial money; not agency expense.
        "TRUST & AGENCY",
    }
)


def is_expense_side(category: str) -> bool:
    return normalize_category(category) not in EXPENSE_EXCLUDED_CATEGORIES


@dataclass(frozen=True)
class CategoryCoverage:
    """Dollar-weighted linkage for one spending category."""

    category: str
    linked_dollars: Decimal
    total_dollars: Decimal

    @classmethod
    def from_rate(cls, category: str, total_dollars: Decimal, rate: Decimal) -> Self:
        """Build from a recorded coverage RATE (what the Phase-0 report preserved)
        rather than from a linked-dollar total."""
        return cls(
            category=category,
            linked_dollars=total_dollars * rate,
            total_dollars=total_dollars,
        )

    @property
    def coverage(self) -> Decimal:
        """Deliberately NOT clamped to [0, 1]. Coverage is dollar-weighted and
        unlinked rows can carry negative amounts (refunds, adjustments), so a
        category can legitimately exceed 100% — Parks OTHERS came in at 100.8%.
        Clamping would hide the artifact the audit page is supposed to disclose.
        Eval case `cov-others-over-100-not-clamped` pins this."""
        if self.total_dollars == 0:
            return Decimal(0)
        return self.linked_dollars / self.total_dollars

    @property
    def expense_side(self) -> bool:
        return is_expense_side(self.category)


@dataclass(frozen=True)
class CoverageBreakdown:
    """Per-category linkage for one agency-fiscal-year, plus the aggregates the
    kill-test verdict and the audit page are both computed from.

    Load-bearing property: every aggregate is derivable from `by_category`
    alone. That is what makes the eval fixture (recorded per-category rows) and
    Phase 1a's SQL (fact-store-derived per-category rows) comparable — they feed
    the same function and must agree.
    """

    agency_code: str
    fiscal_year: str
    by_category: tuple[CategoryCoverage, ...]

    @classmethod
    def from_categories(
        cls, agency_code: str, fiscal_year: str, categories: list[CategoryCoverage]
    ) -> Self:
        return cls(agency_code, fiscal_year, tuple(categories))

    @classmethod
    def from_rows(
        cls,
        agency_code: str,
        fiscal_year: str,
        rows: list[tuple[str, Decimal, bool]],
    ) -> Self:
        """Build from raw transaction rows `(category, amount, is_linked)` — the
        shape Phase 1a's fact-store query produces."""
        totals: dict[str, Decimal] = {}
        linked: dict[str, Decimal] = {}
        for category, amount, row_linked in rows:
            key = normalize_category(category)
            totals[key] = totals.get(key, Decimal(0)) + amount
            if row_linked:
                linked[key] = linked.get(key, Decimal(0)) + amount
        return cls(
            agency_code,
            fiscal_year,
            tuple(
                CategoryCoverage(category, linked.get(category, Decimal(0)), total)
                for category, total in totals.items()
            ),
        )

    @property
    def total_dollars(self) -> Decimal:
        return sum((c.total_dollars for c in self.by_category), Decimal(0))

    @property
    def excluded_dollars(self) -> Decimal:
        """Dollars routed out of expense flux. This is the audit-page disclosure
        figure ($597.8M capital for Parks FY2026), so it is part of the
        definition, not a downstream nicety."""
        return sum(
            (c.total_dollars for c in self.by_category if not c.expense_side), Decimal(0)
        )

    @property
    def expense_side_dollars(self) -> Decimal:
        return sum((c.total_dollars for c in self.by_category if c.expense_side), Decimal(0))

    @property
    def expense_side_linked_dollars(self) -> Decimal:
        return sum((c.linked_dollars for c in self.by_category if c.expense_side), Decimal(0))

    @property
    def expense_side_coverage(self) -> Decimal:
        """The kill-test verdict grain: linkage over expense-side categories only."""
        denominator = self.expense_side_dollars
        if denominator == 0:
            return Decimal(0)
        return self.expense_side_linked_dollars / denominator

    def category(self, name: str) -> CategoryCoverage | None:
        target = normalize_category(name)
        for c in self.by_category:
            if normalize_category(c.category) == target:
                return c
        return None
