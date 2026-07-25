"""Receipt construction, signing, and the sink interface. Deliberately free of
DB imports (the agents package consumes this); persistence lives in
attest.warrant.pg."""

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
    signature: str


def _digest(args: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(args, sort_keys=True, default=str).encode()).hexdigest()


def _sign(payload: str) -> str:
    # HMAC-SHA256 with a server-held key. Skeleton-honest: this proves receipt
    # integrity against casual tampering, not against a compromised host; the
    # deployment upgrade path is asymmetric signatures with key custody outside
    # the app host.
    return hmac.new(settings.receipt_key.encode(), payload.encode(), hashlib.sha256).hexdigest()


def build_receipt(
    run_id: uuid.UUID, tool: str, decision: Decision, args: dict[str, Any]
) -> Receipt:
    digest = _digest(args)
    payload = "|".join(
        [str(run_id), decision.agent, tool, decision.scope.value, str(decision.allowed), digest]
    )
    return Receipt(
        run_id=run_id,
        agent=decision.agent,
        tool=tool,
        scope=decision.scope.value,
        allowed=decision.allowed,
        reason=decision.reason,
        args_digest=digest,
        signature=_sign(payload),
    )


def verify_receipt(r: Receipt) -> bool:
    payload = "|".join([str(r.run_id), r.agent, r.tool, r.scope, str(r.allowed), r.args_digest])
    return hmac.compare_digest(_sign(payload), r.signature)


class ReceiptSink(Protocol):
    def write(self, receipt: Receipt) -> None: ...


class InMemoryReceiptSink:
    def __init__(self) -> None:
        self.receipts: list[Receipt] = []

    def write(self, receipt: Receipt) -> None:
        self.receipts.append(receipt)
