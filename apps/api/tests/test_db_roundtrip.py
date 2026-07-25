"""DB-backed L0 tests: migrations applied, receipts and ledger events actually
land in their schemas. Marked db — gate.sh brings Postgres up first."""

import uuid

import pytest
import sqlalchemy
from sqlalchemy import select

from attest.flightdeck.ledger import LedgerEvent
from attest.flightdeck.pg import PgLedgerWriter
from attest.flightdeck.tables import events, outbox
from attest.warrant.pg import PgReceiptSink
from attest.warrant.policy import WarrantPolicy
from attest.warrant.receipts import build_receipt
from attest.warrant.scopes import Scope
from attest.warrant.tables import receipts

pytestmark = pytest.mark.db


def test_denied_receipt_persists(db_engine: sqlalchemy.Engine) -> None:
    run_id = uuid.uuid4()
    decision = WarrantPolicy().check("scout", Scope.MEMOS_WRITE)
    assert not decision.allowed
    PgReceiptSink().write(
        build_receipt(run_id, "write_memo", decision, {"body": "x"}, seq=1, prev_signature=None)
    )
    with db_engine.connect() as c:
        row = c.execute(select(receipts).where(receipts.c.run_id == run_id)).one()
    assert row.allowed is False
    assert row.agent == "scout"
    assert row.seq == 1


def test_ledger_append_also_writes_outbox_envelope(db_engine: sqlalchemy.Engine) -> None:
    run_id = uuid.uuid4()
    PgLedgerWriter().append(
        LedgerEvent(run_id=run_id, agent="flux", seq=1, event_type="state:gathering")
    )
    with db_engine.connect() as c:
        ev = c.execute(select(events).where(events.c.run_id == run_id)).one()
        env_rows = c.execute(select(outbox.c.envelope)).all()
    assert ev.event_type == "state:gathering"
    assert any(r.envelope.get("run_id") == str(run_id) for r in env_rows)
