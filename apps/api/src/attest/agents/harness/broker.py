"""The ToolBroker — the single dispatch chokepoint between any agent and any
side effect (decision #14, 2026-07-24).

Every dispatch, allowed or denied, produces exactly one signed Warrant receipt.
This is a code boundary in a modular monolith, not a process boundary; the
guarantees are carried by (a) this being the only dispatch path, (b) the
import-lint architecture test, (c) the planted-bypass L0 tests.
"""

import uuid
from typing import Any

from attest.agents.harness.tools import Tool
from attest.warrant.policy import WarrantPolicy
from attest.warrant.receipts import ReceiptSink, build_receipt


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

    def dispatch(self, agent: str, run_id: uuid.UUID, tool_name: str, args: dict[str, Any]) -> Any:
        tool = self._tools.get(tool_name)
        if tool is None:
            raise ToolDenied(agent, tool_name, "unknown tool: deny by default")

        decision = self._policy.check(agent, tool.scope)
        self._receipts.write(build_receipt(run_id, tool_name, decision, args))
        if not decision.allowed:
            raise ToolDenied(agent, tool_name, decision.reason)
        return tool.fn(**args)
