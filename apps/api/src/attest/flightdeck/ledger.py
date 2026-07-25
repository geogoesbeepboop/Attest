"""Run-ledger types and interfaces. Deliberately free of DB imports: the agents
package consumes these; persistence lives in attest.flightdeck.pg."""

import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class LedgerEvent:
    run_id: uuid.UUID
    agent: str
    seq: int
    event_type: str
    payload: dict[str, Any] = field(default_factory=dict)
    model_id: str | None = None
    prompt_hash: str | None = None
    routing_version: str | None = None
    cost_usd: float | None = None
    latency_ms: int | None = None


class LedgerWriter(Protocol):
    def append(self, event: LedgerEvent) -> None: ...


class InMemoryLedgerWriter:
    def __init__(self) -> None:
        self.events: list[LedgerEvent] = []

    def append(self, event: LedgerEvent) -> None:
        self.events.append(event)
