# Agent anatomy cards

One card per fleet agent, answering the twelve design questions below (from the
agent-anatomy reference; inlined here so this repo is self-contained). A card is the
binding design spec for its agent: an agent is built against its card and reviewed
against its card. **A blank is an assigned design hole, never an implicit "figure it
out at integration."** Cards are living documents, updated in-diff.

## The twelve questions (canonical text)

1. **Outcome.** What single demoable or sellable result does this agent own? How is
   user value measured?
2. **Runtime authorization.** Which irreversible actions exist, and which
   deterministic code path owns each? How is that gate itself tested with planted
   failures?
3. **Eval and dependency versions.** Which L0–L3 layers apply? Which model, prompt,
   policy, tool, dataset, environment, and judge versions produced the result? What
   qualifies an upgrade?
4. **Loop and state.** What are gather → decide → act steps, gates, exit conditions,
   maximum turns, retries, and escalation states?
5. **Inputs and egress.** Which inputs may be hostile? Which outbound channels can
   transmit data or trigger action?
6. **Memory and retention.** What memory persists, who may write it, when is it
   stale, how is it verified on read, when is it deleted?
7. **Tools, credentials, and child authority.** Which tools are available, what can
   their credentials touch, which boundary enforces it? Children inherit the parent's
   authority and budget or less, never more.
8. **Human involvement and graduation.** Who approves what today? What evidence and
   deterministic policy move an action between tiers, and what incident demotes it?
9. **Budget and latency.** What token, spend, tool, wall-clock, retry, and
   concurrency ceilings bind the whole execution tree? What happens at each ceiling?
10. **Observability.** Which append-only trace reconstructs model, prompt/policy,
    tools, approvals, decisions, cost, and outcome? What is redacted and retained?
11. **Durability.** What in-flight state persists after a kill? How does a fresh
    process distinguish not-started / in-progress / side-effect-possible / complete?
12. **Failure, termination, concurrency, and compensation.** What happens on refusal,
    timeout, partial success, or non-convergence? Which idempotency key and lease
    prevent duplication? What is the undo for each side effect — or why is there
    none?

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
  policy check + signed, per-run hash-chained receipt per invocation — including
  unknown-tool attempts (the injection case receipts as scope `<unknown>`). A receipt
  attests authorization, not execution; execution lands on the run ledger. This is a
  code boundary in a modular monolith, not a process boundary; its L0 tests include
  planted bypass attempts and an import-lint rule (absolute, relative, and dynamic
  imports) that no agent module reaches side-effectful clients directly.
- **Sub-calls inherit less, never more** (Q7). Any child invocation (a sub-query, a
  routed tool) receives a subset of the parent's Warrant scopes and a slice of its
  remaining budget.
- **Observability** (Q10). Every loop transition, tool call, verdict, and human action
  appends to `run_ledger`. Every event carries the routing-table version and running
  cost today; `model_id`/`prompt_hash` populate on model-call events once live agents
  land (Phase 2). Nothing is redacted (the corpus is public data); retention is
  indefinite (the ledger is the product's audit trail).
- **Budgets** (Q9). Each card declares per-run ceilings (tokens / spend / wall-clock /
  turns / retries / concurrency). The harness enforces tokens, spend, wall-clock,
  turns (→ `ESCALATED(budget)` / `ESCALATED(non_convergence)`), and per-step retries
  (exhaustion → terminal `FAILED`, ledgered). Concurrency ceilings bind the batch
  orchestrator when it lands (Phase 2) — declared now so cards don't churn.
- **Boundary tiers** (Q8). Autonomy per action follows `AUTOMATION_BOUNDARY.md`
  (binding): promotion at N=200 / ≥98% / M=3 defaults with per-task overrides;
  error budget ≤0.5% via sampled audit; demotion automatic and fail-closed. One
  "gate" for M = one run recorded in `apps/api/evals/history.jsonl`, and the
  precision figure is measured over `provenance: sampled` holdout cases only.
- **Eval case provenance** (Q3, locked 2026-07-25). Every case declares
  `authored` (a human wrote input and expectation — proves the component, no
  distributional claim), `recorded` (captured from a real run or source, human-
  adjudicated — a bug museum, biased toward known failures), or `sampled` (drawn
  by a defined procedure from a defined corpus snapshot — the only kind that
  supports a statistical claim). **Once an agent is live, its Band-1 cases are
  recorded pipeline outputs, not hand-authored strings**; hand-authored strings
  belong in L0 tests. Suites also declare `signal`: a score is only reported if
  the grader depends on code or data outside the case file.

## Harness states (Q4 vocabulary shared by all cards)

`PENDING → GATHERING → DECIDING → ACTING → (loop ≤ max_turns) → DONE`
Terminal alternatives: `ESCALATED(reason)` (budget, low_confidence, verifier_violation,
provider_refusal, non_convergence), `FAILED(reason)`. Every transition is a ledger event.
