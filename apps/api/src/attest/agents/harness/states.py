from enum import StrEnum


class RunState(StrEnum):
    PENDING = "pending"
    GATHERING = "gathering"
    DECIDING = "deciding"
    ACTING = "acting"
    DONE = "done"
    ESCALATED = "escalated"
    FAILED = "failed"


class EscalationReason(StrEnum):
    BUDGET = "budget"
    LOW_CONFIDENCE = "low_confidence"
    VERIFIER_VIOLATION = "verifier_violation"
    PROVIDER_REFUSAL = "provider_refusal"
    NON_CONVERGENCE = "non_convergence"
    STALE_INPUT = "stale_input"


TERMINAL_STATES = frozenset({RunState.DONE, RunState.ESCALATED, RunState.FAILED})
