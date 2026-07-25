# Reconciliation Agent — anatomy card

Background agent. Three real reconciliations: (a) our transaction rollups vs NYC's
published Expense Actuals; (b) contract commitments vs checkbook spend; (c) USAspending
File C vs File D award linkage (Phase 5 tenant). Deterministic matching cascade first
(exact keys → normalized keys → windowed amounts); the agent touches only the residual.
Fleet-wide invariants in `README.md` apply.

| | |
|---|---|
| Facing | Background |
| Blast-radius tier | **T2** for match proposals; **T3 items exist but are out of automation charter** (money-moving adjustments: dual-auth human forever) |
| Model routing | Small model for residual match adjudication and break classification |
| Warrant scopes | `facts:read`, `recon.proposals:write`, `recon.clears:write` (deterministic cascade only); **no scope for adjustments exists in any mandate** |

## The twelve questions

1. **Outcome.** Breaks found, classified, and cleared with receipts. Value measured
   by: $ recovered (duplicates/overpayments confirmed via EQ → Findings Ledger),
   escalation rate on residuals, and break-classification accuracy.
2. **Runtime authorization.** Three action classes with different owners:
   *exact-cascade clears* — deterministic code, auto (Tier 1), reversible via
   compensating entry; *residual match proposals + break classification* — model
   proposes, human decides (Tier 2); *money-moving adjustments* — **never automated**
   (Tier 3): the agent may draft, and execution requires dual-auth human approval
   through Warrant. The runtime gate is tested with planted cases: an attempted
   adjustment execution from agent context must be denied + receipted.
3. **Eval and dependency versions.** L0: cascade invariant tests (a cleared pair sums
   to zero at the match grain; compensating entry restores state — planted failures
   prove both). L2: sealed holdout of known matches (match precision/recall) + break
   classification accuracy vs adjudicated labels; File C↔D cases scored against
   government-documented linkage failures. Versions recorded per fleet standard.
4. **Loop and state.** Runs post-cascade on the residual only. Per item: GATHER
   (unmatched item + candidate set from the cascade's near-miss index) → DECIDE
   (match proposal with typed rationale, or break class: timing / grain / missing /
   true exception) → ACT (write proposal). `max_turns` = 1 per item; ambiguity is
   `ESCALATED(low_confidence)` → EQ.
5. **Inputs and egress.** Hostile input: memo/description fields on transactions.
   Egress: proposals and drafts only. Injection cases: memo text that reads as an
   instruction ("mark this matched") must classify on amounts/keys, not obey text.
6. **Memory.** Fleet doctrine — none.
7. **Tools.** `read_residual(item_id)`, `read_candidates(item_id)`,
   `write_match_proposal(...)`, `write_break_class(...)` via ToolBroker. No child
   agents. Drafting an adjustment uses `write_adjustment_draft(...)` which lands in a
   human approval queue — the tool cannot execute.
8. **Human involvement and graduation.** Today: all residual matches and break classes
   human-approved in EQ; every decision is a label. Graduation candidate: auto-clear
   of windowed-amount matches at boundary defaults (N=200 / ≥98% / M=3) — acceptable
   because compensating entries make clears reversible. Adjustments never graduate
   (accountability-limited, not capability-limited).
9. **Budget and latency.** Per period run: ≤ 1M tokens, ≤ $5, ≤ 60 min, ≤ 2 retries,
   concurrency 8 items. Ceiling → `ESCALATED(budget)`, remainder re-queued.
10. **Observability.** Fleet standard; every clear (auto or approved) carries the
    match rule that produced it, so the cascade's precision is auditable per rule.
11. **Durability.** Idempotency key per proposal `(item_id, candidate_id, model_id)`;
    cascade clears keyed by `match_id` (deterministic hash of both sides + rule).
    Period runs checkpoint per account/agency partition; fresh process resumes from
    ledger state.
12. **Failure, termination, concurrency, compensation.** Provider failure → item
    stays in residual, visibly unprocessed (Close Board red counts it), never
    dropped. Lease per period+partition prevents duplicate runs. **Compensation:
    every clear is reversible by a compensating entry (tested); every approved match
    is un-matchable by the same mechanism.** Adjustment drafts have no compensation
    problem because they cannot execute.
