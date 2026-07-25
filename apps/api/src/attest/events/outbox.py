from collections.abc import AsyncIterator
from dataclasses import dataclass

import anyio
from sqlalchemy import func, select

from attest.db import session
from attest.events.envelope import Envelope, heartbeat
from attest.flightdeck.tables import outbox

POLL_SECONDS = 1.0
HEARTBEAT_EVERY_POLLS = 15


@dataclass(frozen=True)
class FeedItem:
    id: int | None  # None for heartbeats (not resumable, not stored)
    envelope: Envelope


async def stream_envelopes(start_after: int | None = None) -> AsyncIterator[FeedItem]:
    """Broadcast semantics: each connection holds its own cursor and reads
    `id > cursor` in insertion order — N clients each see every event, and a
    reconnect resumes from Last-Event-ID. Rows are never claimed or mutated on
    read; retention is by age (Phase 1 housekeeping), not by publication.
    Heartbeats keep the connection observably alive when the fleet is quiet.

    (Note: DB access here is sync-in-async, one short query per poll per
    connection — acceptable at skeleton scale, revisit with listen/notify if
    connection counts grow.)"""
    if start_after is not None:
        cursor = start_after
    else:
        with session() as s:
            cursor = s.execute(select(func.coalesce(func.max(outbox.c.id), 0))).scalar_one()

    polls_since_event = 0
    while True:
        with session() as s:
            rows = s.execute(
                select(outbox.c.id, outbox.c.envelope)
                .where(outbox.c.id > cursor)
                .order_by(outbox.c.id)
                .limit(100)
            ).all()
        if rows:
            polls_since_event = 0
            for r in rows:
                cursor = r.id
                yield FeedItem(id=r.id, envelope=Envelope.model_validate(r.envelope))
        else:
            polls_since_event += 1
            if polls_since_event >= HEARTBEAT_EVERY_POLLS:
                polls_since_event = 0
                yield FeedItem(id=None, envelope=heartbeat())
        await anyio.sleep(POLL_SECONDS)
