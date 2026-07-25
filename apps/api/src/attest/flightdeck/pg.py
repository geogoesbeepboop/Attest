from sqlalchemy import insert

from attest.db import session
from attest.events.envelope import Envelope
from attest.flightdeck.ledger import LedgerEvent
from attest.flightdeck.tables import events, outbox


class PgLedgerWriter:
    """Appends the ledger event and its public envelope in ONE transaction —
    the outbox pattern guarantees no envelope reaches the feed without its
    ledger row (and none is skipped on write). Delivery to any given client is
    the cursor contract in events/outbox.py: every connection replays every
    row after its cursor."""

    def append(self, event: LedgerEvent) -> None:
        env = Envelope.from_ledger(event)
        with session() as s:
            s.execute(
                insert(events).values(
                    run_id=event.run_id,
                    agent=event.agent,
                    seq=event.seq,
                    event_type=event.event_type,
                    payload=event.payload,
                    model_id=event.model_id,
                    prompt_hash=event.prompt_hash,
                    routing_version=event.routing_version,
                    cost_usd=event.cost_usd,
                    latency_ms=event.latency_ms,
                )
            )
            s.execute(insert(outbox).values(envelope=env.model_dump(mode="json")))
