"""The ToolBroker — the single dispatch chokepoint between any agent and any
side effect (decision #14, 2026-07-24).

Every dispatch — allowed, denied, or unknown-tool — produces exactly one
signed, chained Warrant receipt. Unknown tools receipt with scope "<unknown>":
under the hostile-data doctrine, a prompt-injected model requesting
`transfer_funds` is the single most audit-worthy event in the system and must
never vanish. This is a code boundary in a modular monolith, not a process
boundary; the guarantees are carried by (a) this being the only dispatch path,
(b) the import-lint architecture test, (c) the planted L0 tests."""

import uuid
from typing import Any

from attest.agents.harness.tools import Tool
from attest.warrant.policy import WarrantPolicy
from attest.warrant.receipts import Receipt, ReceiptSink, build_receipt, build_receipt_raw

UNKNOWN_SCOPE = "<unknown>"


class ToolDenied(Exception):
    def __init__(self, agent: str, tool: str, reason: str) -> None:
        self.agent, self.tool, self.reason = agent, tool, reason
        super().__init__(f"warrant denied {agent} -> {tool}: {reason}")


class ToolBroker:
    def __init__(
        self, policy: WarrantPolicy, receipt_sink: ReceiptSink, tools: dict[str, Tool]
    ) -> None:
        self._policy = policy
        self._receipts = receipt_sink
        self._tools = tools
        # Per-run chain state: seq counter + last signature (receipts.verify_chain).
        self._chain: dict[uuid.UUID, tuple[int, str]] = {}

    def _emit(self, receipt: Receipt) -> None:
        self._chain[receipt.run_id] = (receipt.seq, receipt.signature)
        self._receipts.write(receipt)

    def _next_link(self, run_id: uuid.UUID) -> tuple[int, str | None]:
        seq, sig = self._chain.get(run_id, (0, None))
        return seq + 1, sig

    def dispatch(self, agent: str, run_id: uuid.UUID, tool_name: str, args: dict[str, Any]) -> Any:
        seq, prev = self._next_link(run_id)

        tool = self._tools.get(tool_name)
        if tool is None:
            reason = "unknown tool: deny by default"
            self._emit(
                build_receipt_raw(
                    run_id, agent, tool_name, UNKNOWN_SCOPE, False, reason, args, seq, prev
                )
            )
            raise ToolDenied(agent, tool_name, reason)

        decision = self._policy.check(agent, tool.scope)
        self._emit(build_receipt(run_id, tool_name, decision, args, seq, prev))
        if not decision.allowed:
            raise ToolDenied(agent, tool_name, decision.reason)
        return tool.fn(**args)
