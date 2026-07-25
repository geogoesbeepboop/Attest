"""The Warrant scope registry — mirrors the anatomy cards in docs/agents/.

Deny-by-default: an agent may invoke a tool only if the tool's scope appears in
the agent's granted set. Reserved scopes exist in the registry but are not
granted (Close Copilot ships Phase 3; its scopes are reserved now per decision
#4 so the schema and policy shape don't churn later).

Agents can never expand their own permissions: this module has no runtime
mutation API by design; changes are code changes reviewed by a human
(AUTOMATION_BOUNDARY Tier 3).
"""

from enum import StrEnum


class Scope(StrEnum):
    DOCS_READ = "docs:read"
    FACTS_READ = "facts:read"
    MEMOS_READ = "memos:read"
    MEMOS_WRITE = "memos:write"
    RULES_READ = "rules:read"
    STAGING_EXTRACTION_WRITE = "staging.extraction:write"
    ER_PROPOSALS_WRITE = "er.proposals:write"
    ER_MERGES_WRITE = "er.merges:write"  # exists; propose-only until promotion
    RECON_PROPOSALS_WRITE = "recon.proposals:write"
    RECON_CLEARS_WRITE = "recon.clears:write"  # deterministic cascade only
    POLICY_FLAGS_WRITE = "policy.flags:write"
    CLOSE_STATE_READ = "close_state:read"
    EXCEPTIONS_READ = "exceptions:read"
    COPILOT_PROPOSALS_WRITE = "copilot.proposals:write"


GRANTED: dict[str, frozenset[Scope]] = {
    "extraction": frozenset({Scope.DOCS_READ, Scope.STAGING_EXTRACTION_WRITE}),
    "entity-resolution": frozenset({Scope.FACTS_READ, Scope.ER_PROPOSALS_WRITE}),
    "reconciliation": frozenset(
        {Scope.FACTS_READ, Scope.RECON_PROPOSALS_WRITE, Scope.RECON_CLEARS_WRITE}
    ),
    "flux": frozenset({Scope.FACTS_READ, Scope.MEMOS_WRITE}),
    "policy": frozenset({Scope.FACTS_READ, Scope.RULES_READ, Scope.POLICY_FLAGS_WRITE}),
    # Scout is strictly read-only: the absence of write scopes IS the gate.
    "scout": frozenset({Scope.FACTS_READ, Scope.MEMOS_READ, Scope.RULES_READ}),
}

# Reserved, not granted. Granting is a Phase-3 human decision (signed mandate).
RESERVED: dict[str, frozenset[Scope]] = {
    "close-copilot": frozenset(
        {
            Scope.CLOSE_STATE_READ,
            Scope.EXCEPTIONS_READ,
            Scope.FACTS_READ,
            Scope.COPILOT_PROPOSALS_WRITE,
        }
    ),
}
