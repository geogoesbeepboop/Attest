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
   (no cherry-picked runs). N, M, thresholds set in the eval-layer round.
2. **Reversibility** — a tested compensating-action path exists.
3. **Bounded blast radius** — per-action mandate caps configured in Warrant.
4. **Governance** — a human in the controller role signs the expanded mandate in
   Warrant, and the mandate change is itself receipted on the chain.

**Demotion is automatic and fail-closed:** a drift alarm or gate regression
re-raises the confidence bar immediately, no approval required.

**The observable:** escalation rate at fixed error budget — the KPI that falls
as models improve and evidence accumulates, converting model progress into
scope without ever moving the floor by fiat.

## Per-agent snapshot (today → possible future)

| Agent | Autonomous today | Propose-only today | Never | Future promotion candidate |
|---|---|---|---|---|
| Extraction | Parse + contract check | Low-confidence cells | — | Auto-accept high-confidence cells vs Socrata overlap |
| Entity Resolution | Blocking + candidate generation | Hard-pair merges | — | Auto-merge above calibrated bar w/ sampled audit |
| Reconciliation | Deterministic cascade + exact clears | Residual matches, break classes | Money-moving adjustments (dual-auth forever) | Auto-clear windowed-amount matches after precision history |
| Flux | Full narrative generation (span-verified) | — | Sign-off on the close | — (already at ceiling by design) |
| Policy | Retrieval + evidence assembly | Violation flags | External referral | Auto-flag for recurrent, previously-confirmed patterns |
| Scout / Ask | Routing + answering (span-verified) | — | — | — |
