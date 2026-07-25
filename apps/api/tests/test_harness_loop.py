"""L0 tests for the thin loop: budgets bind, escalations are typed, every
transition lands on the ledger (anatomy Q4/Q9/Q10)."""

from typing import Any

from attest.agents.harness.loop import AgentRun, Budget, StepResult
from attest.agents.harness.states import EscalationReason, RunState
from attest.flightdeck.ledger import InMemoryLedgerWriter

BUDGET = Budget(max_tokens=100, max_usd=1.0, max_wall_seconds=60, max_turns=3)


def _noop(ctx: Any) -> StepResult:
    return StepResult(output=ctx)


def test_happy_path_reaches_done_and_ledgers_every_transition() -> None:
    ledger = InMemoryLedgerWriter()
    run = AgentRun("flux", BUDGET, ledger)
    out = run.execute(
        gather=_noop, decide=_noop, act=lambda ctx: StepResult(output="memo", done=True)
    )
    assert out == "memo"
    assert run.state is RunState.DONE
    types = [e.event_type for e in ledger.events]
    assert types[0] == "run_started"
    assert types[1:] == ["state:gathering", "state:deciding", "state:acting", "state:done"]
    assert all(e.run_id == run.run_id for e in ledger.events)
    assert [e.seq for e in ledger.events] == list(range(1, len(ledger.events) + 1))


def test_planted_budget_breach_escalates_never_truncates() -> None:
    """PLANTED FAILURE (Q9): a decide step that burns past the token ceiling
    must produce ESCALATED(budget), not a quietly shortened run."""
    ledger = InMemoryLedgerWriter()
    run = AgentRun("extraction", BUDGET, ledger)
    run.execute(
        gather=_noop,
        decide=lambda ctx: StepResult(output=ctx, tokens_used=10_000),
        act=lambda ctx: StepResult(output="should-not-complete", done=True),
    )
    assert run.state is RunState.ESCALATED
    assert run.escalation is EscalationReason.BUDGET
    assert ledger.events[-1].event_type == "state:escalated"


def test_max_turns_exhaustion_is_non_convergence() -> None:
    ledger = InMemoryLedgerWriter()
    run = AgentRun("scout", BUDGET, ledger)
    run.execute(gather=_noop, decide=_noop, act=_noop)  # never signals done
    assert run.state is RunState.ESCALATED
    assert run.escalation is EscalationReason.NON_CONVERGENCE


def test_raising_step_retries_then_fails_terminally_on_ledger() -> None:
    """PLANTED FAILURE (Q12): a step that keeps raising (e.g. a ToolDenied
    from the broker) must exhaust retries, land a terminal state:failed ledger
    event, and re-raise — never a dangling non-terminal run."""
    ledger = InMemoryLedgerWriter()
    run = AgentRun("scout", BUDGET, ledger)

    def bad_act(ctx: Any) -> StepResult:
        raise RuntimeError("tool denied")

    import pytest

    with pytest.raises(RuntimeError):
        run.execute(gather=_noop, decide=_noop, act=bad_act)
    assert run.state is RunState.FAILED
    assert run.terminal
    types = [e.event_type for e in ledger.events]
    assert types[-1] == "state:failed"
    # 1 original attempt + max_retries retries, each ledgered
    assert types.count("step_error") == BUDGET.max_retries + 1


def test_transient_failure_recovers_within_retries() -> None:
    ledger = InMemoryLedgerWriter()
    run = AgentRun("flux", BUDGET, ledger)
    calls = {"n": 0}

    def flaky_gather(ctx: Any) -> StepResult:
        calls["n"] += 1
        if calls["n"] == 1:
            raise TimeoutError("transient")
        return StepResult(output=ctx)

    out = run.execute(
        gather=flaky_gather, decide=_noop, act=lambda c: StepResult(output="ok", done=True)
    )
    assert out == "ok"
    assert run.state is RunState.DONE
    assert [e.event_type for e in ledger.events].count("step_error") == 1


def test_every_ledger_event_carries_routing_version() -> None:
    ledger = InMemoryLedgerWriter()
    run = AgentRun("flux", BUDGET, ledger)
    run.execute(gather=_noop, decide=_noop, act=lambda c: StepResult(output=1, done=True))
    assert all(e.routing_version for e in ledger.events)


def test_step_escalation_reason_propagates() -> None:
    ledger = InMemoryLedgerWriter()
    run = AgentRun("entity-resolution", BUDGET, ledger)
    run.execute(
        gather=_noop,
        decide=lambda ctx: StepResult(output=None, escalate=EscalationReason.LOW_CONFIDENCE),
        act=_noop,
    )
    assert run.state is RunState.ESCALATED
    assert run.escalation is EscalationReason.LOW_CONFIDENCE
