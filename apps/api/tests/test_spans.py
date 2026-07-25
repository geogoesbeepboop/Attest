"""L0 tests for the span-binding protocol: agents cite, never compute. Planted
failures prove the verifier catches what it claims (unbound numerics, unknown
facts, value mismatches) — these are the Band-1 guarantee's foundation."""

from attest.core.spans import Verdict, verify_spans, violations

FACTS = {"f1": "42.1%", "f2": "1,204"}


def lookup(fact_id: str) -> str | None:
    return FACTS.get(fact_id)


def test_bound_matching_span_verifies() -> None:
    v = verify_spans("Spending rose ⟦fact:f1⟧42.1%⟦/fact⟧ this period.", lookup)
    assert [x.verdict for x in v] == [Verdict.VERIFIED]


def test_planted_unbound_numeric_is_violation() -> None:
    """PLANTED FAILURE: a bare number in prose (model doing arithmetic) must
    surface as UNBOUND_NUMERIC, never pass silently."""
    v = verify_spans("Spending rose 42.1% this period.", lookup)
    assert [x.verdict for x in v] == [Verdict.UNBOUND_NUMERIC]


def test_planted_unknown_fact_is_violation() -> None:
    v = verify_spans("⟦fact:nope⟧7⟦/fact⟧", lookup)
    assert [x.verdict for x in v] == [Verdict.UNKNOWN_FACT]


def test_planted_value_mismatch_is_violation() -> None:
    """PLANTED FAILURE: binding to a real fact but rendering a different value
    (the classic silent-corruption case) must be VALUE_MISMATCH."""
    v = verify_spans("⟦fact:f1⟧43.1%⟦/fact⟧", lookup)
    assert [x.verdict for x in v] == [Verdict.VALUE_MISMATCH]


def test_mixed_document_orders_verdicts_by_position() -> None:
    text = "Rows: ⟦fact:f2⟧1,204⟦/fact⟧; change 9% unbound; ⟦fact:f1⟧42.1%⟦/fact⟧."
    v = verify_spans(text, lookup)
    assert [x.verdict for x in v] == [
        Verdict.VERIFIED,
        Verdict.UNBOUND_NUMERIC,
        Verdict.VERIFIED,
    ]
    assert len(violations(v)) == 1
