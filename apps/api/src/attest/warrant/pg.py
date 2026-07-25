from sqlalchemy import insert

from attest.db import session
from attest.warrant.receipts import Receipt
from attest.warrant.tables import receipts


class PgReceiptSink:
    def write(self, receipt: Receipt) -> None:
        with session() as s:
            s.execute(
                insert(receipts).values(
                    run_id=receipt.run_id,
                    agent=receipt.agent,
                    tool=receipt.tool,
                    scope=receipt.scope,
                    allowed=receipt.allowed,
                    reason=receipt.reason,
                    args_digest=receipt.args_digest,
                    seq=receipt.seq,
                    prev_signature=receipt.prev_signature,
                    signature=receipt.signature,
                    meta={},
                )
            )
