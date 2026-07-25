# The Automation Boundary

What Attest automates today, what it refuses to automate, why, and the mechanism
by which the boundary moves. Standing principle (from IDEATION.md §0): **models
raise the ceiling of what *could* be automated; this document is the floor of
what *may* be automated.** The floor moves only by evidence + governance — never
by a model release alone.

## Tier 1 — Autonomous (agents act, no human in the loop)

| What | Why it's safe to automate |
|---|---|
| Deterministic computation: rollups, variances, derivation trees, recon cascade on exact/normalized keys | No model in the loop; reproducible from source rows; the fact store *is* the audit trail |
| Narrative & analysis generation (Flux narratives, Ask answers) | Read-only output, verifiable by construction: every numeric span binds to a fact or is rejected; unverifiable claims render as violations, never silently |
| Ingest + data-contract enforcement (quarantine) | Conservative by default; reversible; violations surface amber on the Close Board |
| Exact-match reconciliation clearing | Deterministic match; clearing is reversible via compensating entry |
| Usage metering + billing postings (Clearing) | Idempotent, double-entry, reversible; refusal defaults to unbilled |

Error budget here: **zero tolerance for numeric claims**, enforced by the
verifier, not the model. Agents are prohibited from arithmetic.

## Tier 2 — Propose-only (agent proposes with confidence + rationale + citations; human decides)

| What | Why a human decides today |
|---|---|
| Fuzzy entity-resolution merges (hard pairs) | A wrong merge corrupts downstream joins and is expensive to reverse |
| Non-exact recon match proposals + break classification (timing / grain / missing / true exception) | Judgment calls with material consequences; confidence not yet calibrated against enough labeled history |
| Policy flags (potential procurement-rule violations) | Accusation-shaped output; false positives are costly to trust |
| Adjustment & dispute drafts | Money-adjacent; drafts feed Tier-3 approval paths |

Every approval/rejection becomes a label (the flywheel). Within Tier 2 a
calibrated confidence bar exists: once the promotion criteria below are met for
a task type, above-bar items may auto-accept **with sampled human audit**
(5–10%) — this is how Tier 2 tightens toward Tier 1 gradually instead of
flipping a switch.

## Tier 3 — Never automated (in this product's charter)

| What | Why "never" |
|---|---|
| External money movement (payment adjustments, vendor payments) | Always dual-auth human approval through Warrant. Accountability is legal, not technical: a human principal must own the action (SOX-style control). A perfect model changes nothing here. |
| Close sign-off / attestation | Agents assemble the evidence pack; a human signs. The product's thesis is receipts *for* human accountability, not replacement of it. |
| Changing Warrant policies, mandates, or error budgets | Governance is human-only. Agents can never expand their own permissions — self-escalation is the canonical agent-security failure mode, and prohibiting it is a non-negotiable invariant. |
| Publishing findings externally | Reputational/legal blast radius; human release decision. |

These are **accountability-limited, not capability-limited**. They move only if
the institution's governance changes — never because a benchmark improved.

## How the boundary moves (promotion mechanism)

A task type promotes (Tier-2 confidence bar lowers, or a task graduates toward
Tier 1) only when **all four** hold:

1. **Evidence** — ≥N accumulated human adjudications for the task type, and
   precision ≥ threshold on the sealed holdout across M consecutive eval gates
   (no cherry-picked runs). **Defaults (set 2026-07-24, groundwork round):
   N = 200, precision ≥ 98%, M = 3.** Per-task-type overrides scale with blast
   radius (see table below); overrides may only be stricter than or equal to
   the defaults for tasks whose failures are expensive to reverse.

   **"Gate" is defined (2026-07-25): one run recorded in
   `apps/api/evals/history.jsonl`** via `./evals.sh --record`. Recording is an
   act of a session closing a contract and is committed with the evidence
   packet; CI does not record, so pushes cannot inflate the count. M = 3 there-
   fore means three consecutive contract closes. Before this, "gate" was
   ambiguous — three CI runs of one commit? three merges? — and the rule was
   literally unimplementable because no run history existed.

   **Precision is measured over `provenance: sampled` holdout cases only**
   (2026-07-25). `authored` cases carry no distributional claim, and `recorded`
   cases are deliberately biased toward known failures — a precision figure over
   either is not a statistic. Until a sampled holdout exists (Phase 1a draws
   one), no task type can satisfy this clause, which is the correct fail-closed
   state rather than a gap to work around.
2. **Reversibility** — a tested compensating-action path exists.
3. **Bounded blast radius** — per-action mandate caps configured in Warrant.
4. **Governance** — a human in the controller role signs the expanded mandate in
   Warrant, and the mandate change is itself receipted (warrant.mandates row +
   signed receipt).

**Demotion is automatic and fail-closed:** a drift alarm or gate regression
re-raises the confidence bar immediately, no approval required.

**The observable:** escalation rate at fixed error budget — the KPI that falls
as models improve and evidence accumulates, converting model progress into
scope without ever moving the floor by fiat.

### Promotion parameters (binding as of 2026-07-24)

| Task type | N (adjudications) | Precision | M (gates) | Why the override |
|---|---|---|---|---|
| Default (any task type) | 200 | ≥ 98% | 3 | Floor for everything not listed |
| ER hard-pair auto-merge | 500 | ≥ 99% | 3 | Wrong merge corrupts downstream joins; expensive to reverse |
| Recon windowed-amount auto-clear | 200 | ≥ 98% | 3 | Reversible via compensating entry — defaults suffice |
| Extraction high-confidence cell auto-accept | 200 | ≥ 98% | 3 | Quarantine + contract checks bound the damage |
| Policy auto-flag (recurrent confirmed patterns) | 500 | ≥ 99% | 3 | Accusation-shaped; false positives burn trust non-linearly |

### The error budget, operationally (set 2026-07-24)

**Budget: ≤ 0.5% of auto-accepted decisions per task type per period found wrong.**
Measurement: the mandatory sampled human audit (5–10% of auto-accepts, uniform
random within task type) plus any downstream detection (a later human reversal,
a contract violation traced back, a drift alarm root-caused to an auto-accept).
Breach of budget in any period → **automatic demotion** (bar re-raises to
propose-only, fail-closed, no approval required) + a Flightdeck postmortem entry.
Re-promotion requires meeting the full four-part mechanism again from current
evidence. The trigger is the observed audit error rate exceeding the budget — which at
demo volumes means **a single confirmed error in the audit sample demotes**
(1 error in any sample under 200 is > 0.5%). That is deliberately fail-closed:
small samples cannot *prove* the budget holds, so any observed error ends
autonomy until evidence re-accumulates. Zero observed errors sustains the
promotion; the residual uncertainty of a small clean sample is disclosed on the
Flightdeck dashboard (audit n per task type per period) rather than hidden.

## Per-agent snapshot (today → possible future)

| Agent | Autonomous today | Propose-only today | Never | Future promotion candidate |
|---|---|---|---|---|
| Extraction | Parse + contract check | Low-confidence cells | — | Auto-accept high-confidence cells vs Socrata overlap |
| Entity Resolution | Blocking + candidate generation | Hard-pair merges | — | Auto-merge above calibrated bar w/ sampled audit |
| Reconciliation | Deterministic cascade + exact clears | Residual matches, break classes | Money-moving adjustments (dual-auth forever) | Auto-clear windowed-amount matches after precision history |
| Flux | Full narrative generation (span-verified) | — | Sign-off on the close | — (already at ceiling by design) |
| Policy | Retrieval + evidence assembly | Violation flags | External referral | Auto-flag for recurrent, previously-confirmed patterns |
| Scout / Ask | Routing + answering (span-verified) | — | — | — |
| Close Copilot (Phase 3) | — | Next-action proposals, evidence-pack drafts | Executing any proposed action (humans act through each action's own gate); close sign-off | Ranking prominence only, at boundary defaults |
