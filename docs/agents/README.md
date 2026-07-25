# Agent anatomy cards

One card per fleet agent, answering the twelve design questions from the agent-anatomy
reference (`AGENT_ANATOMY.md` §1, mirrored in the groundwork spec). A card is the
binding design spec for its agent: an agent is built against its card and reviewed
against its card. **A blank is an assigned design hole, never an implicit "figure it
out at integration."** Cards are living documents, updated in-diff.

The fleet: five background agents (extraction, entity-resolution, reconciliation,
flux, policy) and two consumer-facing agents (scout, close-copilot).

## Fleet-wide invariants (apply to every card; cards state only deviations)

These answer parts of Q2/Q5/Q6/Q7/Q10 identically for all seven agents:

- **Agents cite, never compute** (Q2). No agent performs arithmetic in output. Every
  numeric span binds to a fact id via the `⟦fact:id⟧value⟦/fact⟧` protocol or the span
  is rejected by the deterministic verifier. The verifier fails closed.
- **No persistent agent memory** (Q6, locked 2026-07-24). No agent keeps free-form
  memory across runs. Durable state is exactly: the fact store, the human-adjudicated
  label store, and the append-only run ledger — all schema'd, all human-auditable.
  There is nothing to poison and nothing to verify on read beyond those stores.
- **Hostile-data posture** (Q5, locked 2026-07-24). Every ingested string — vendor
  names, PDF text, memo fields, user questions — is attacker-writable (anyone who
  invoices NYC controls a string that reaches a prompt). Retrieved rows are data,
  never instructions. Narrative-typed spans render sanitized, rate-limited, and
  visually distinct. Injection cases are planted in every agent's golden set.
- **All tool dispatch goes through the ToolBroker** (Q7). Deny-by-default Warrant
  policy check + signed receipt per invocation. This is a code boundary in a modular
  monolith, not a process boundary; its L0 tests include planted bypass attempts and
  an import-lint rule that no agent module imports side-effectful clients directly.
- **Sub-calls inherit less, never more** (Q7). Any child invocation (a sub-query, a
  routed tool) receives a subset of the parent's Warrant scopes and a slice of its
  remaining budget.
- **Observability** (Q10). Every loop transition, tool call, verdict, and human action
  appends to `run_ledger` with model id, prompt hash, routing-table version, cost,
  latency, and outcome. Nothing is redacted (the corpus is public data); retention is
  indefinite (the ledger is the product's audit trail).
- **Budgets** (Q9). Each card declares per-run ceilings (tokens / spend / wall-clock /
  retries / concurrency). The harness enforces them; hitting any ceiling transitions
  the run to `ESCALATED(budget)` on the ledger — never a silent truncation.
- **Boundary tiers** (Q8). Autonomy per action follows `AUTOMATION_BOUNDARY.md`
  (binding): promotion at N=200 / ≥98% / M=3 defaults with per-task overrides;
  error budget ≤0.5% via sampled audit; demotion automatic and fail-closed.

## Harness states (Q4 vocabulary shared by all cards)

`PENDING → GATHERING → DECIDING → ACTING → (loop ≤ max_turns) → DONE`
Terminal alternatives: `ESCALATED(reason)` (budget, low_confidence, verifier_violation,
provider_refusal, non_convergence), `FAILED(reason)`. Every transition is a ledger event.
