from collections.abc import AsyncIterator

import anyio
from sqlalchemy import func, select, update

from attest.db import session
from attest.events.envelope import Envelope, heartbeat
from attest.flightdeck.tables import outbox

POLL_SECONDS = 1.0
HEARTBEAT_EVERY_POLLS = 15


async def stream_envelopes() -> AsyncIterator[Envelope]:
    """Poll the outbox, yield unpublished envelopes in insertion order, stamp
    published_at. Heartbeats keep the SSE connection observably alive when the
    fleet is quiet."""
    polls_since_event = 0
    while True:
        batch: list[Envelope] = []
        with session() as s:
            rows = s.execute(
                select(outbox.c.id, outbox.c.envelope)
                .where(outbox.c.published_at.is_(None))
                .order_by(outbox.c.id)
                .limit(100)
            ).all()
            if rows:
                s.execute(
                    update(outbox)
                    .where(outbox.c.id.in_([r.id for r in rows]))
                    .values(published_at=func.now())
                )
                batch = [Envelope.model_validate(r.envelope) for r in rows]
        if batch:
            polls_since_event = 0
            for env in batch:
                yield env
        else:
            polls_since_event += 1
            if polls_since_event >= HEARTBEAT_EVERY_POLLS:
                polls_since_event = 0
                yield heartbeat()
        await anyio.sleep(POLL_SECONDS)
