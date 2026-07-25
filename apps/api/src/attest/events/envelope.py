"""The versioned event envelope (decision #15, 2026-07-24).

SCHEMA_VERSION changes are breaking-change events for every consumer, starting
with our own frontend reducer. Bump deliberately; document in docs/specs/.
"""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from pydantic import BaseModel, Field

if TYPE_CHECKING:
    from attest.flightdeck.ledger import LedgerEvent

SCHEMA_VERSION = "1"


class Envelope(BaseModel):
    type: str
    schema_version: str = SCHEMA_VERSION
    run_id: str | None = None
    agent: str | None = None
    ts: datetime = Field(default_factory=lambda: datetime.now(UTC))
    payload: dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_ledger(cls, event: "LedgerEvent") -> "Envelope":
        return cls(
            type=event.event_type,
            run_id=str(event.run_id),
            agent=event.agent,
            payload=event.payload,
        )


def heartbeat() -> Envelope:
    return Envelope(type="heartbeat")
