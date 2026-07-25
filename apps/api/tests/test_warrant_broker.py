"""L0 verifier tests for the runtime action gate (anatomy §4: the runtime
action gate owns authorization; these planted failures prove the gate catches
what it claims to catch)."""

import uuid
from dataclasses import replace

import pytest

from attest.agents.harness.broker import UNKNOWN_SCOPE, ToolBroker, ToolDenied
from attest.agents.harness.tools import Tool
from attest.warrant.policy import WarrantPolicy
from attest.warrant.receipts import InMemoryReceiptSink, verify_chain, verify_receipt
from attest.warrant.scopes import GRANTED, RESERVED, Scope

RUN = uuid.uuid4()


def make_broker(sink: InMemoryReceiptSink) -> ToolBroker:
    tools = {
        "read_facts": Tool("read_facts", Scope.FACTS_READ, lambda **kw: "facts"),
        "write_memo": Tool("write_memo", Scope.MEMOS_WRITE, lambda **kw: "memo-id"),
        "write_staging_cells": Tool(
            "write_staging_cells", Scope.STAGING_EXTRACTION_WRITE, lambda **kw: "staged"
        ),
    }
    return ToolBroker(WarrantPolicy(), sink, tools)


def test_granted_scope_dispatches_and_receipts() -> None:
    sink = InMemoryReceiptSink()
    result = make_broker(sink).dispatch("flux", RUN, "write_memo", {"body": "x"})
    assert result == "memo-id"
    assert len(sink.receipts) == 1
    assert sink.receipts[0].allowed is True
    assert verify_receipt(sink.receipts[0])


def test_planted_bypass_scout_write_is_denied_and_receipted() -> None:
    """PLANTED FAILURE (scout anatomy card Q2): Scout attempting any write tool
    must be denied — the absence of a scope IS the gate."""
    sink = InMemoryReceiptSink()
    with pytest.raises(ToolDenied):
        make_broker(sink).dispatch("scout", RUN, "write_memo", {"body": "injected"})
    assert len(sink.receipts) == 1  # denial is receipted, not silent
    assert sink.receipts[0].allowed is False
    assert verify_receipt(sink.receipts[0])


def test_unknown_agent_denied_by_default() -> None:
    sink = InMemoryReceiptSink()
    with pytest.raises(ToolDenied):
        make_broker(sink).dispatch("not-a-fleet-agent", RUN, "read_facts", {})
    assert sink.receipts[0].allowed is False


def test_unknown_tool_denied_and_receipted() -> None:
    """The injection case (hostile-data doctrine): a prompt-injected model
    emitting `transfer_funds` is the most audit-worthy event in the system —
    it must leave a receipt, scope '<unknown>', allowed=false."""
    sink = InMemoryReceiptSink()
    with pytest.raises(ToolDenied):
        make_broker(sink).dispatch("flux", RUN, "transfer_funds", {"amount": 1})
    assert len(sink.receipts) == 1
    r = sink.receipts[0]
    assert r.allowed is False
    assert r.scope == UNKNOWN_SCOPE
    assert r.tool == "transfer_funds"
    assert verify_receipt(r)


def test_copilot_scopes_reserved_not_granted() -> None:
    """Decision #4: Close Copilot scopes exist in the registry but are NOT
    granted until Phase 3's signed mandate."""
    assert "close-copilot" in RESERVED
    assert "close-copilot" not in GRANTED
    sink = InMemoryReceiptSink()
    with pytest.raises(ToolDenied):
        make_broker(sink).dispatch("close-copilot", RUN, "read_facts", {})


def test_receipt_signature_detects_field_tampering() -> None:
    sink = InMemoryReceiptSink()
    make_broker(sink).dispatch("flux", RUN, "write_memo", {"body": "x"})
    r = sink.receipts[0]
    assert not verify_receipt(replace(r, agent="scout"))
    assert not verify_receipt(replace(r, reason="rewritten rationale"))
    assert not verify_receipt(replace(r, seq=r.seq + 1))


def test_receipt_chain_detects_deletion_and_reorder() -> None:
    """A run's receipts are a hash chain: dropping or swapping a middle
    receipt breaks verify_chain even though each row still self-verifies."""
    sink = InMemoryReceiptSink()
    broker = make_broker(sink)
    run = uuid.uuid4()
    broker.dispatch("flux", run, "read_facts", {})
    with pytest.raises(ToolDenied):
        broker.dispatch("flux", run, "transfer_funds", {})  # the denial is link 2
    broker.dispatch("flux", run, "write_memo", {"body": "x"})

    chain = sink.receipts
    assert len(chain) == 3
    assert verify_chain(chain)
    assert not verify_chain([chain[0], chain[2]])  # deletion detected
    assert not verify_chain([chain[1], chain[0], chain[2]])  # reorder detected
    assert all(verify_receipt(r) for r in chain)  # ...though each row is valid
