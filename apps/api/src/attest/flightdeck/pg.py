from sqlalchemy import insert

from attest.db import session
from attest.events.envelope import Envelope
from attest.flightdeck.ledger import LedgerEvent
from attest.flightdeck.tables import events, outbox


class PgLedgerWriter:
    """Appends the ledger event and its public envelope in ONE transaction —
    the outbox pattern is what makes the SSE feed trustworthy: no event on the
    feed that isn't on the ledger, and vice versa."""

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
