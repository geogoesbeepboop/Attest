# Entity Resolution Agent — anatomy card

Background agent. Canonicalizes vendor names across agencies and links
contract↔spend↔vendor. Deterministic blocking + candidate generation; the model only
adjudicates hard pairs. Fleet-wide invariants in `README.md` apply.

| | |
|---|---|
| Facing | Background |
| Blast-radius tier | **T2** — a wrong merge corrupts downstream joins |
| Model routing | Small model for pair adjudication (the distillation target); frontier only for the initial labeling bootstrap |
| Warrant scopes | `facts:read`, `er.proposals:write`; `er.merges:write` exists but is **gated propose-only** until promotion |

## The twelve questions

1. **Outcome.** One canonical entity per real-world vendor, with links across
   contract/spend/payroll rows. Value measured by: pairwise F1 on the sealed
   adjudicated set, and vendor spend concentration surfaced ($ negotiation leverage,
   Findings Ledger entries).
2. **Runtime authorization.** The consequential action is the merge. Today every
   hard-pair merge is propose-only; the deterministic owner of merge execution is the
   EQ approval path (human click → merge applied by deterministic code). Auto-merge
   above the calibrated bar is the promotion candidate and requires the strictest
   override in the boundary table (N=500 / ≥99% / M=3) because reversal is expensive.
   Gate tested with planted wrong-merge cases that must be denied/escalated.
3. **Eval and dependency versions.** L1: recorded adjudications replayed on prompt
   changes. L2: pairwise F1 on sealed holdout; calibration curve (confidence vs
   observed precision) recorded per model version — promotion consumes this curve.
   Distillation reporting: cost/latency/quality deltas of small model vs frontier,
   honestly, including a negative result if it comes to that.
4. **Loop and state.** GATHER (candidate pair + context rows) → DECIDE (same-entity
   verdict + confidence + typed rationale) → ACT (write proposal). `max_turns` = 1
   per pair (no self-iteration; ambiguity is escalation, not retries).
   `ESCALATED(low_confidence)` → EQ hard-pair queue.
5. **Inputs and egress.** Hostile input: vendor names are the canonical
   attacker-controlled string. Egress: proposal rows only. Injection golden cases:
   name strings containing instruction-shaped text must be treated as opaque
   identifiers.
6. **Memory.** Fleet doctrine — none. The label store (human adjudications) is the
   only accumulating state, and it is human-written by construction.
7. **Tools.** `read_pair_context(pair_id)`, `write_proposal(verdict)` via ToolBroker.
   No child agents.
8. **Human involvement and graduation.** Today: every merge is human-approved in the
   EQ; approvals/rejections become labels (the flywheel). Graduation: auto-merge above
   the calibrated confidence bar with 5–10% sampled audit, per the boundary override
   row. Demotion: one confirmed wrong auto-merge in the audit sample demotes
   (error budget math in `AUTOMATION_BOUNDARY.md`).
9. **Budget and latency.** Per batch (≤ 1,000 pairs): ≤ 500k tokens, ≤ $3, ≤ 30 min,
   ≤ 2 retries per transient failure, concurrency 8 pairs. Ceiling →
   `ESCALATED(budget)` with the unprocessed remainder re-queued, never dropped.
10. **Observability.** Fleet standard; each proposal ledger event carries pair id,
    blocking partition, confidence, and rationale type — the calibration curve is
    computed from the ledger, not a side channel.
11. **Durability.** Idempotency key `(pair_id, model_id, prompt_hash)` — re-running a
    batch never duplicates proposals. Batch checkpoint per blocking partition; fresh
    process resumes from the last completed partition recorded on the ledger.
12. **Failure, termination, concurrency, compensation.** Provider refusal → pair
    escalates to EQ (human sees it; never silently skipped). Lease per blocking
    partition prevents concurrent duplicate batches. **Compensation: `unmerge` is a
    first-class tested operation** — it restores prior entity ids and relinks
    dependent rows; every merge receipt records the pre-merge state needed to run it.
    Facts derived from a later-unmerged entity are recomputed by the deterministic
    pipeline (fact versioning, not in-place edits).
