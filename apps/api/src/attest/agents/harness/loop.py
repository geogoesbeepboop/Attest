"""The gather → decide → act loop. Deterministic code owns the control flow;
the model only ever appears inside the injected `decide` callable.

Budget ceilings are enforced here (anatomy Q9): hitting any ceiling transitions
the run to ESCALATED(budget) — never a silent truncation. A step that raises is
retried up to `max_retries`, then transitions the run to FAILED and re-raises —
every path to termination leaves a terminal ledger event (anatomy Q10/Q12).
Concurrency ceilings on anatomy cards bind the batch orchestrator (Phase 2),
not this single-run loop."""

import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from attest.agents.harness.states import TERMINAL_STATES, EscalationReason, RunState
from attest.flightdeck.ledger import LedgerEvent, LedgerWriter
from attest.flightdeck.routing import ROUTING_VERSION


@dataclass(frozen=True)
class Budget:
    max_tokens: int
    max_usd: float
    max_wall_seconds: float
    max_turns: int
    max_retries: int = 2


@dataclass
class Usage:
    tokens: int = 0
    usd: float = 0.0
    started_at: float = field(default_factory=time.monotonic)

    def wall_seconds(self) -> float:
        return time.monotonic() - self.started_at


@dataclass(frozen=True)
class StepResult:
    """What a decide/act callable returns to the loop."""

    output: Any
    tokens_used: int = 0
    usd_used: float = 0.0
    done: bool = False
    escalate: EscalationReason | None = None


Step = Callable[[Any], StepResult]


class AgentRun:
    def __init__(self, agent: str, budget: Budget, ledger: LedgerWriter) -> None:
        self.agent = agent
        self.run_id = uuid.uuid4()
        self.budget = budget
        self.usage = Usage()
        self.state = RunState.PENDING
        self.escalation: EscalationReason | None = None
        self._ledger = ledger
        self._seq = 0
        self._append("run_started", {"budget": self.budget.__dict__})

    def _append(self, event_type: str, payload: dict[str, Any]) -> None:
        self._seq += 1
        # model_id/prompt_hash populate on model-call events once live agents
        # land (Phase 2); routing_version is stamped on every event now so any
        # run is attributable to a routing-table version from the ledger alone.
        self._ledger.append(
            LedgerEvent(
                run_id=self.run_id,
                agent=self.agent,
                seq=self._seq,
                event_type=event_type,
                payload=payload,
                routing_version=ROUTING_VERSION,
                cost_usd=self.usage.usd,
            )
        )

    def _transition(self, state: RunState, payload: dict[str, Any] | None = None) -> None:
        self.state = state
        self._append(f"state:{state.value}", payload or {})

    def _over_budget(self) -> bool:
        return (
            self.usage.tokens > self.budget.max_tokens
            or self.usage.usd > self.budget.max_usd
            or self.usage.wall_seconds() > self.budget.max_wall_seconds
        )

    def _consume(self, result: StepResult) -> None:
        self.usage.tokens += result.tokens_used
        self.usage.usd += result.usd_used

    def _run_step(self, state: RunState, step: Step, context: Any) -> StepResult:
        """Run one step with retry-on-exception. Exhausted retries → FAILED
        (terminal, ledgered) and the exception propagates to the caller."""
        attempts = 0
        while True:
            try:
                return step(context)
            except Exception as exc:
                attempts += 1
                self._append(
                    "step_error",
                    {
                        "state": state.value,
                        "error_type": type(exc).__name__,
                        "attempt": attempts,
                        "retries_left": max(0, self.budget.max_retries - attempts),
                    },
                )
                if attempts > self.budget.max_retries:
                    self._transition(RunState.FAILED, {"error_type": type(exc).__name__})
                    raise

    def execute(self, gather: Step, decide: Step, act: Step, initial: Any = None) -> Any:
        """Run the loop to a terminal state. Returns the last act output."""
        context: Any = initial
        output: Any = None
        for _turn in range(self.budget.max_turns):
            for state, step in (
                (RunState.GATHERING, gather),
                (RunState.DECIDING, decide),
                (RunState.ACTING, act),
            ):
                self._transition(state)
                result = self._run_step(state, step, context)
                self._consume(result)
                context = result.output
                if state is RunState.ACTING:
                    output = result.output
                if result.escalate is not None:
                    self.escalation = result.escalate
                    self._transition(RunState.ESCALATED, {"reason": result.escalate.value})
                    return output
                if self._over_budget():
                    self.escalation = EscalationReason.BUDGET
                    self._transition(
                        RunState.ESCALATED,
                        {"reason": "budget", "usage": {"tokens": self.usage.tokens}},
                    )
                    return output
                if result.done:
                    self._transition(RunState.DONE)
                    return output
        # Loop exhausted max_turns without convergence.
        self.escalation = EscalationReason.NON_CONVERGENCE
        self._transition(RunState.ESCALATED, {"reason": "non_convergence"})
        return output

    @property
    def terminal(self) -> bool:
        return self.state in TERMINAL_STATES
