"""Receipt construction, signing, chaining, and the sink interface.
Deliberately free of DB imports (the agents package consumes this);
persistence lives in attest.warrant.pg.

A receipt attests AUTHORIZATION (the broker's allow/deny decision), not
execution outcome — execution lands on the run ledger. Receipts for one run
form a hash chain (`prev_signature` + `seq` inside the signed payload), so
deleting or reordering a run's receipts breaks verification. Honest limits:
HMAC with a server-held key proves integrity against casual tampering, not
against a compromised host (upgrade path: asymmetric keys held outside the app
host); cross-run deletion of an entire run's receipts is detected by joining
against the run ledger, not by the chain itself."""

import hashlib
import hmac
import json
import uuid
from dataclasses import dataclass
from typing import Any, Protocol

from attest.config import settings
from attest.warrant.policy import Decision


@dataclass(frozen=True)
class Receipt:
    run_id: uuid.UUID
    agent: str
    tool: str
    scope: str
    allowed: bool
    reason: str
    args_digest: str
    seq: int
    prev_signature: str | None
    signature: str


def _digest(args: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(args, sort_keys=True, default=str).encode()).hexdigest()


def _payload(
    run_id: uuid.UUID,
    agent: str,
    tool: str,
    scope: str,
    allowed: bool,
    reason: str,
    args_digest: str,
    seq: int,
    prev_signature: str | None,
) -> str:
    return "|".join(
        [
            str(run_id),
            agent,
            tool,
            scope,
            str(allowed),
            reason,
            args_digest,
            str(seq),
            prev_signature or "genesis",
        ]
    )


def _sign(payload: str) -> str:
    return hmac.new(settings.receipt_key.encode(), payload.encode(), hashlib.sha256).hexdigest()


def build_receipt_raw(
    run_id: uuid.UUID,
    agent: str,
    tool: str,
    scope: str,
    allowed: bool,
    reason: str,
    args: dict[str, Any],
    seq: int,
    prev_signature: str | None,
) -> Receipt:
    digest = _digest(args)
    sig = _sign(_payload(run_id, agent, tool, scope, allowed, reason, digest, seq, prev_signature))
    return Receipt(
        run_id=run_id,
        agent=agent,
        tool=tool,
        scope=scope,
        allowed=allowed,
        reason=reason,
        args_digest=digest,
        seq=seq,
        prev_signature=prev_signature,
        signature=sig,
    )


def build_receipt(
    run_id: uuid.UUID,
    tool: str,
    decision: Decision,
    args: dict[str, Any],
    seq: int,
    prev_signature: str | None,
) -> Receipt:
    return build_receipt_raw(
        run_id,
        decision.agent,
        tool,
        decision.scope.value,
        decision.allowed,
        decision.reason,
        args,
        seq,
        prev_signature,
    )


def verify_receipt(r: Receipt) -> bool:
    expected = _sign(
        _payload(
            r.run_id, r.agent, r.tool, r.scope, r.allowed, r.reason,
            r.args_digest, r.seq, r.prev_signature,
        )
    )
    return hmac.compare_digest(expected, r.signature)


def verify_chain(receipts: list[Receipt]) -> bool:
    """Verify a single run's receipts as an unbroken chain: every signature
    valid, seqs consecutive from 1, each prev_signature linking the prior."""
    prev: str | None = None
    for i, r in enumerate(receipts, start=1):
        if r.seq != i or r.prev_signature != prev or not verify_receipt(r):
            return False
        prev = r.signature
    return True


class ReceiptSink(Protocol):
    def write(self, receipt: Receipt) -> None: ...


class InMemoryReceiptSink:
    def __init__(self) -> None:
        self.receipts: list[Receipt] = []

    def write(self, receipt: Receipt) -> None:
        self.receipts.append(receipt)
