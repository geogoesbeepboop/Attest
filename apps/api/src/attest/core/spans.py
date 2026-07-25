"""The span-binding protocol: agents cite, never compute.

Generation emits `⟦fact:abc123⟧42.1%⟦/fact⟧` inline. Verification is a lookup +
exact match against the fact store, per span, streamable. A numeric span outside
a fact binding is a violation; a bound span whose text does not match the fact's
rendered value is a violation. The verifier fails closed: no verdict, no ship.

This module is the deterministic owner of that guarantee (anatomy §2: runtime
authority stays deterministic). Full fact-store-backed verification lands in
Phase 2; the protocol, parser, and verdict types are binding now.

PROTOCOL RULE — delimiter escaping (binding, locked 2026-07-25): the span
delimiters ⟦⟧ are reserved to the emitter. Every data-derived string (vendor
names, memo text, fact labels — attacker-writable under the hostile-data
doctrine) MUST pass `escape_delimiters` before entering any prompt or
assembled output; otherwise data containing a well-formed span would verify as
if the emitter had bound it. Escaped delimiters render as visually similar
brackets and any numerics inside them fail closed as unbound.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum

SPAN_RE = re.compile(r"⟦fact:(?P<fact_id>[A-Za-z0-9_\-.]+)⟧(?P<text>.*?)⟦/fact⟧", re.DOTALL)
# Numeric content outside a bound span. Deliberately aggressive: years, counts,
# percentages — anything number-shaped must be bound or the span is a violation.
NUMERIC_RE = re.compile(r"\d[\d,.]*%?")


class Verdict(StrEnum):
    VERIFIED = "verified"
    UNKNOWN_FACT = "unknown_fact"
    VALUE_MISMATCH = "value_mismatch"
    UNBOUND_NUMERIC = "unbound_numeric"


@dataclass(frozen=True)
class SpanVerdict:
    verdict: Verdict
    fact_id: str | None
    text: str
    start: int
    end: int


FactLookup = Callable[[str], str | None]
"""fact_id -> canonical rendered value, or None if the fact does not exist."""


def verify_spans(text: str, lookup: FactLookup) -> list[SpanVerdict]:
    """Verify every span in `text`. O(1) lookup per span; order = document order."""
    verdicts: list[SpanVerdict] = []
    bound_ranges: list[tuple[int, int]] = []

    for m in SPAN_RE.finditer(text):
        bound_ranges.append((m.start(), m.end()))
        fact_id, span_text = m.group("fact_id"), m.group("text")
        rendered = lookup(fact_id)
        if rendered is None:
            verdict = Verdict.UNKNOWN_FACT
        elif span_text.strip() != rendered:
            verdict = Verdict.VALUE_MISMATCH
        else:
            verdict = Verdict.VERIFIED
        verdicts.append(SpanVerdict(verdict, fact_id, span_text, m.start(), m.end()))

    for m in NUMERIC_RE.finditer(text):
        if not any(start <= m.start() and m.end() <= end for start, end in bound_ranges):
            verdicts.append(
                SpanVerdict(Verdict.UNBOUND_NUMERIC, None, m.group(), m.start(), m.end())
            )

    verdicts.sort(key=lambda v: v.start)
    return verdicts


def violations(verdicts: list[SpanVerdict]) -> list[SpanVerdict]:
    return [v for v in verdicts if v.verdict is not Verdict.VERIFIED]


def escape_delimiters(data: str) -> str:
    """Neutralize span delimiters in attacker-writable strings before they
    reach a prompt or output assembly. ⟬⟭ are lookalikes with no protocol
    meaning, so a smuggled span degrades to inert text whose numerics are
    flagged as unbound (fail closed)."""
    return data.replace("⟦", "⟬").replace("⟧", "⟭")
