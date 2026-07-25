# Flux Agent — anatomy card

Background agent whose output surfaces directly in the UI. Plan-vs-actuals variance
narratives per agency × budget_code × period from the fact store, under the
span-binding protocol (IDEATION §4). Expense-side categories only; capital surfaces
explicitly on the audit page (kill-test decision). Fleet-wide invariants in
`README.md` apply.

| | |
|---|---|
| Facing | Background → renders on Flux View |
| Blast-radius tier | T1 — read-only narrative; the span verifier is the gate |
| Model routing | Frontier model for synthesis (the one place quality is the product) |
| Warrant scopes | `facts:read`, `memos:write` (draft status only) |

## The twelve questions

1. **Outcome.** A variance narrative per material flux row whose every figure is
   hover-traceable and whose causal claims are typed. Value measured by: 100%
   span-binding (Band 1, pinned), driver-attribution correctness vs computed
   decompositions, materiality-selection score (Band 2), and mid-period overspend
   drivers caught in time to reallocate ($ redirected, Findings Ledger).
2. **Runtime authorization.** No side effects beyond a draft memo row. The
   deterministic owner is the **span verifier**: a numeric span that does not bind to
   a fact id with exact value match is a violation; the memo ships with a red badge
   or is blocked per severity — never silently dropped. Verifier tested with planted
   unbound spans, wrong-value bindings, and arithmetic smuggled into prose (Band 1
   cases). Verifier timeout → fail closed: memo held, not shipped unverified.
3. **Eval and dependency versions.** Band 1 (L0-enforced, pinned at 100%):
   span-binding, citation validity, zero agent arithmetic. Band 2 (L2, climbs):
   driver attribution vs decomposition facts; materiality selection scored by a
   human-calibrated LLM judge with a preregistered rubric (judge model + rubric
   version recorded per run; judge recalibrated against human ratings each gate).
   What model upgrades move here: violations/draft, retries, tokens per accepted
   memo — visible in Flightdeck COGS, not in Band 1 scores.
4. **Loop and state.** GATHER (variance fact + decomposition facts + prior-period
   facts) → DECIDE (select drivers, draft with `⟦fact:id⟧` spans, typed sentences:
   figure / driver / narrative) → ACT (submit draft; verifier runs per-span during
   streaming). `max_turns` = 2 (one redraft on violations); still violating →
   `ESCALATED(verifier_violation)` with the red-badged draft attached.
5. **Inputs and egress.** Hostile input: fact *labels* (vendor names inside driver
   decompositions) — figures are safe by construction, labels are strings. Egress:
   the rendered memo is the channel; `narrative`-typed sentences are rate-limited per
   memo, sanitized, and visually distinct. Injection cases: a vendor name containing
   marketing/instruction text must render inert inside a driver clause.
6. **Memory.** Fleet doctrine — none. Prior-period narratives are facts/memos read
   through tools, not remembered.
7. **Tools.** `read_variance(fact_id)`, `read_decomposition(fact_id)`,
   `submit_draft(memo)` via ToolBroker. No child agents.
8. **Human involvement and graduation.** Already at its ceiling by design: narrative
   generation is autonomous because the verifier owns correctness; close sign-off is
   never automated (Tier 3, human attestation). No promotion path exists or is
   sought — this card documents that as a decision, not a gap.
9. **Budget and latency.** Per memo: ≤ 60k tokens, ≤ $1, ≤ 3 min, 1 redraft.
   Per period run: ≤ $25, ≤ 45 min, concurrency 4 memos. Ceiling →
   `ESCALATED(budget)`; memos not yet drafted show as pending on Flux View, never
   half-written.
10. **Observability.** Fleet standard + per-span verdicts on the ledger (span, fact
    id, verdict, latency) — the "citations verified during synthesis" claim is
    replayable from the ledger alone.
11. **Durability.** Idempotency key `(flux_row_id, facts_watermark, prompt_hash)`:
    a redeployment mid-run resumes; a new data drop (new watermark) is a new memo
    version, never an edit. Draft submission is atomic (one row, one transaction).
12. **Failure, termination, concurrency, compensation.** Provider refusal → flux row
    renders computed figures without narrative + amber badge (the numbers never
    depend on the model). Non-convergence after redraft → escalated with violations
    visible. Lease per (flux_row, watermark). Compensation: memos are versioned;
    retraction is a new version with a retraction notice — the ledger keeps the
    history (auditability means never unpublishing silently).
