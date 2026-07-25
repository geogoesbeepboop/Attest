# Attest — an auditability-first agentic close & variance platform

**Working name:** Attest (an attestation is what an auditor signs; every number in this
product can testify to where it came from). Alternates: Ledgerline, Fluxbook.

**One-line pitch:** A fleet of AI agents runs the month-end close and plan-vs-actuals
variance analysis for the biggest, messiest enterprise whose general ledger happens to be
public — the City of New York ($110B+/yr, millions of checkbook transactions) — and every
figure the agents produce is hover-traceable to source rows, with citations verified
*during* synthesis, not after.

**Thesis:** The industry's named unsolved problem in agentic finance is auditability, not
capability. Everyone can generate a variance narrative; nobody can prove one. Attest is
built so that provenance is the architecture, not a feature: agents cannot emit a figure
that the system cannot trace.

---

## 0. Status & decisions (updated 2026-07-24, groundwork round)

**GROUNDWORK ROUND CLOSED (2026-07-24).** The eval-layer + architecture planning round
(HANDOFF next-step #1) ran as four decision rounds; full rationale and Mermaid in
`docs/specs/2026-07-groundwork-architecture.md` (the binding spec). Decisions, dated
2026-07-24:

1. **Modular monolith** — Warrant/Flightdeck/Clearing are internal packages with hard
   interfaces and separate Postgres schemas; no premature services.
2. **Stack: FastAPI/Pydantic + Next 16/React 19/TS strict**, coupled by OpenAPI→TS
   codegen with a CI drift gate (the §7 deferred decision, now closed).
3. **Agent substrate: thin custom loop** on the Anthropic API — the loop state machine,
   budgets, and escalation states are our deterministic code, writing the run ledger
   natively. No agent framework.
4. **Close Copilot added** as second consumer-facing agent (propose-only, ships Phase 3,
   Warrant scopes + event schema reserved from Phase 1). Fleet = 7 agents.
5. **Postgres only** — single engine, schema per layer, SQL transforms in-database.
6. **Build lives in this repo** as a monorepo; decision trail stays with the code.
7. **Promotion numbers set** (AUTOMATION_BOUNDARY.md now binding): N=200 adjudications,
   precision ≥98%, M=3 consecutive gates; per-task overrides scale with blast radius.
8. **Error budget: ≤0.5%** of auto-accepted decisions per task type per period, measured
   by the 5–10% sampled human audit; breach → automatic fail-closed demotion.
9. **Holdouts encrypted in-repo** (age via pyrage), decrypt key CI-only.
10. **Doctrines locked:** *no persistent agent memory* (durable state = fact store +
    labels + run ledger only) and *hostile-data posture* (every ingested string is
    attacker-writable; injection cases planted in every golden set).
11. **Eval harness: custom pytest-based** two-band runner (Flightdeck is a portfolio
    surface, not a framework fight).
12. **Hosting:** full corpus on Fly/Railway (~$5–15/mo) + Vercel free for web.

**Eval-infra round (2026-07-25)** — full spec in
`docs/specs/2026-07-eval-infra-hardening.md`:

13. **Signal split:** a suite scores into a reported band only if its grader
    depends on code or data outside the case file. Retired the tautological
    `routing_replay` suite, which was printing a fabricated `mean=1.000`.
    Mechanics cases still block on failure — signal governs aggregation, never
    gating.
14. **Case provenance** (`authored` / `recorded` / `sampled`) with a
    non-authored floor in the manifest that only ratchets up. Promotion
    precision is measured over `sampled` holdout cases only.
15. **Run history is a committed JSONL**, one line per recorded run; a recorded
    run is the definition of one "gate" for the M=3 promotion rule (previously
    ambiguous and unimplementable). `flightdeck.eval_runs` stays unwritten until
    Phase 1a has a deployed environment.
16. **Holdout axis = held-out fiscal year:** golden FY2024–25 plus FY2026 for
    agencies 846/056 (already published in `phase0/kill_test_report.md`, so
    sealing them would be theatre); sealed holdout FY2026 for all other
    agencies; rotation on each year close. Enforced by the runner.
17. **`dataset_version` versions the case file; `snapshot_id` versions the
    data** — previously conflated. Sources are live and mutable, so a case file
    that does not pin bytes is not reproducible.
18. **Open item:** the ~98.9% Parks expense-side figure quoted in §0.1 below
    does not reconcile with the per-category rows `phase0/kill_test_report.md`
    itself prints — they derive **99.13%**; NYPD reconciles exactly at 99.79%.
    The kill-test verdict is unaffected (both far above the 60% threshold) but
    the figure is not derivable from committed data. Prefer "≥99% expense-side,
    Parks" in external prose until Phase 1a resolves it from real data. See the
    2026-07-25 addendum in the report.

---

## 0.1 Prior status & decisions (ideation/Phase-0 era — predates §0's groundwork round; kept verbatim for the audit trail)

**KILL TEST: PASSED — and CLOSED by run 2 (2026-07-25, both runs by George; verbatim
output in `phase0/kill_test_report.md`).** The per-category breakdown confirmed the
capital-vs-expense hypothesis exactly: Parks' gap is $597.8M of capital contracts at
0.0% linkage (they map to the capital plan by design); expense-side coverage is ~98.9%
(Parks — **see §0 item 18: this figure does not reconcile with the report's own
per-category rows, which derive 99.13%; open item**) and ~99.8% (NYPD, reconciles
exactly). Expense flux scopes to expense-side spending categories;
capital is surfaced explicitly on the audit page, never silently dropped. What the
numbers decided, per the pre-committed rules:

1. **The join mechanism is proven.** NYPD (056): 97.4% of $7.13B in FY2026 spend links
   to budget lines at agency × budget_code. When the data is expense-shaped, the
   linkage is near-total — the architecture's core assumption holds.
2. **Flux grain locked: agency × budget_code**, joined on codes, with object-class
   detail from the budget side. The expense-category *name* path is dead (≈8% both
   agencies) — names don't crosswalk; codes do. No name-matching heuristics get built.
3. **Parks (846) at 51.7% is a data-shape finding, not a failure of the mechanism.**
   Working hypothesis: Parks spend is heavily capital (construction), and capital
   spending doesn't map to the *expense* budget by design. `kill_test.py` now breaks
   coverage down by `spending_category` to confirm; expense flux will be measured
   against expense-side categories only, with capital spend routed to the capital
   plan or explicitly excluded — surfaced on the audit page, never silently dropped.
4. **Classification feature: CUT.** Oklahoma test fired exactly as pre-committed:
   payee→category lookup hits 94.8% on Parks (100% payee overlap) — the label is
   derivable from vendor identity, so LLM classification there would be circular
   theater. The Exception Queue scopes to reconciliation + entity resolution. The cut
   itself is a portfolio artifact: documented negative result, decided by data in
   week zero instead of discovered in week six.

Remaining Phase-0 work: optionally extend the audit to 3–5 more agencies, then
freeze the data contracts + fact-store schema. The floor on agent autonomy —
what may act alone, what only proposes, what is never automated, and the
four-part promotion mechanism that moves tasks between tiers — is specified in
`AUTOMATION_BOUNDARY.md` and is binding on Warrant policy design and the
eval-layer round.

**Why this product compounds with model progress — the mechanism (sharpened per
George's pushback: "will evals show the model getting more right, or flat performance
at lower cost? what is truly at the crux?").** The honest answer is *both, in
different places, by design* — and the crux is a third number entirely.

- **Band 1 — guarantee-bound tasks: evals flat at ceiling forever, costs fall.**
  Span-binding, arithmetic correctness, citation validity are enforced by the
  verifier, not the model — a figure either binds to the fact store or is rejected.
  These evals pin at 100% by construction and a better model cannot move them. What
  it moves: violations per draft, retries, tokens per accepted memo, cost per case.
  "Same score, N× cheaper" is the expected — and correct — result here, because the
  guarantee never belonged to the model. Visible in Flightdeck's cost ledger and the
  Clearing margin join.
- **Band 2 — judgment-bound tasks: evals genuinely climb.** Hard-pair entity
  adjudication, break classification on ambiguous reconciliations, materiality and
  driver selection, policy-flag precision, routing on vague asks — scored against
  human-adjudicated ground truth with real headroom. Better models score higher.
- **The crux: the escalation rate at a fixed error budget.** The pipeline is
  deterministic cascade → model → human queue, and the human queue is the expensive
  end. Evals plus Warrant thresholds define an error budget — how much residual risk
  is tolerated before a human must look. When Band-2 accuracy climbs, more items
  clear that bar without escalation. **The one number that falls with every model
  generation is the human-escalation rate**, and it converts directly into scope:
  finer flux grains, more reconciliations, more tenants per reviewer, lower price
  per analysis. Models raise the ceiling of what *could* be automated; the product
  owns the floor that decides what *may* be automated — and sells the closing of
  the gap.
- **Why that isn't competing with the model:** what "right" means here is defined by
  our yardstick — golden datasets, sealed holdouts, accumulated human adjudications —
  and the threshold at which an agent may act without a human is a governance
  decision embedded in Warrant, signed off by a controller. A new frontier model
  arrives knowing neither NYC's break taxonomy nor anyone's error budget; it must be
  measured by us to be usable here. That makes each release an input we price
  (through the gate, into the routing table) rather than a rival. Secondary effect:
  better frontier models are better distillation teachers, so high-volume bands get
  cheaper again.
- **Eval-design consequence (binding on the eval-layer round):** report saturating
  guarantees separately from climbing judgment metrics, or the dashboard lies in
  both directions. Headline KPIs: escalation rate at fixed error budget, cost per
  accepted case, value surfaced per period (Findings Ledger).

**DECIDED: build the Attest Stack** — Attest as the workload core, wrapped in three named
layers carried from ideation Rounds 2–4: **Warrant** (deny-by-default permission gateway,
spending mandates, dual-auth, signed receipts), **Flightdeck** (golden datasets, CI eval
gates, drift, cost-incurred ledger, postmortems), **Clearing** (x402-metered usage,
double-entry billing ledger, refusal as unbilled). Decision is **contingent on the Phase-0
kill tests passing** (`phase0/kill_test.py`). Grid Desk (energy shadow settlement) is the
pre-committed fallback; Workpaper (federal single audits) is second fallback. Full round
history lives on the ideation board artifact.

Layer clarity settled in Round 4 — no layer "owns tracing"; one agent action fans into
four trails: number provenance (core fact store), authorization (Warrant receipts),
execution + cost-incurred (Flightdeck run ledger), usage + billing (Clearing). Flightdeck
faces inward (is the agent good, what does it cost us — COGS); Clearing faces outward
(was the customer billed exactly right — revenue). Their join is per-analysis gross
margin. George's reframe, adopted: Clearing doubles as internal tooling for
customer-facing teams — the usage/billing surface support and sales would actually use.

**Live feasibility check (run 2026-07-25, from the ideation session):**

| Source | Status | Evidence |
|---|---|---|
| Expense Budget `mwzb-yiwb` (Socrata) | ✅ live, updated 2026-07-08 | FY2026 rows pulled; full key grain confirmed: `agency_number` × `unit_appropriation_number` × `budget_code_number` × `object_class_number` × `object_code`, with adopted/modified/plan amounts |
| Checkbook NYC API + data feeds | ✅ live, sanctioned | api-page documents POST-XML, 20k records/call, `records_from` paging; data-feeds tool serves CSV/XML per agency; Advanced Search filters spending by Department, Expense Category, **Budget Code** — so the spending→budget join key exists |
| Expense Actuals `7yay-m4ae` + By-Funding `nrik-v7ws` | ✅ live | agency-level actuals (rounded to $000s) — the independent rollup-integrity check |
| Financial Plan Statements – Obligation `hjjq-k984` | ✅ live, **monthly**, updated 2026-06-03 | new find: OMB's own monthly plan-vs-actual per agency — strengthens intra-year flux beyond the 3×/yr budget snapshots |
| USAspending API | ✅ live | FY2026 Q3 data returning on `toptier_agencies` |

**Value thesis (George, 2026-07-25 — supersedes any framing that reads as "correctness
is the goal"):** presenting provably-right numbers is the *floor*, not the goal. The goal
is intelligence that drives decisions with direct bottom-line impact — at a scale and
safety level impossible by feeding an LLM raw data and saying "fix this." Auditability is
the *license to act*: nobody wires an unverified LLM claim into a money-moving decision;
verified + permissioned + evaled output can actually be acted on. Product implications:

- Every agent's output must terminate in a decision with dollars attached, not a report:
  Recon → duplicate/overpayment recovery ($ recovered); Flux → mid-period overspend
  drivers caught in time to reallocate ($ redirected); Policy → split-purchase /
  threshold-gaming leakage ($ avoided + exposure closed); Entity Resolution → vendor
  spend concentration ($ negotiation leverage); close automation → days-to-close cut
  (cost + decision cadence).
- New surface, small build: a **Findings Ledger** — every confirmed exception/insight
  carries an estimated dollar impact and a disposition (recovered / avoided /
  reallocated / accepted-with-reason), so the platform reports "value surfaced this
  period: $X across N findings" with the same rigor as its eval scores. The demo close
  changes accordingly: not just "provable end to end" but "the fleet surfaced $X this
  period — here are the receipts."
- The "why not just an LLM" answer, stated once: millions of rows don't fit a context
  window; arithmetic can't be trusted unverified; raw models can't be safely permitted
  to act; upgrades can't be safely shipped without evals; decisions can't be defended
  without a trail. The four subsystems exist to convert model capability into decisions
  a CFO will sign.

**New risk found (now a Phase-0 question):** the Spending API returns expense category
and department as *names* in observed samples, while the budget dataset keys on *codes* —
the crosswalk (via Checkbook's Budget domain reference and/or budget-code join) is real
work and is exactly what the kill-test coverage number quantifies. Bulk pulls are blocked
from the ideation sandbox (egress policy), so the quantitative linkage number must come
from running `phase0/kill_test.py` on an open network. Everything structural — access,
keys, grains, update cadence — is verified.

---

## 1. Why this direction, and why it survives every prior kill

| Prior kill | Why Attest doesn't die the same way |
|---|---|
| Month-end close on Oklahoma P-card data (circular ground truth: MCC assigned by acquiring bank from merchant identity — lookup beats LLM) | None of Attest's agent tasks are "predict a label that was deterministically derived from an input column." The core tasks are cross-system reconciliation (matching, not labeling), narrative synthesis verified against computed figures, and entity resolution scored against registries. Where classification appears (object-code suggestion), the code is assigned by agency accounting staff from PO/contract context, not derivable from vendor identity — and we verify non-circularity in Phase 0 before building on it (see §10 kill criteria). |
| jim flux/variance terminal (gate can't verify derivations; tolerance wider than signal; causal claims unguarded; annual-only; no streaming) | Attest is designed from scratch around the exact four failures: (a) derivation trees are first-class — a derived figure carries its formula and child facts; (b) tolerance is exact-match on our own computed pipeline outputs, not ±2% against third-party filings; (c) causal claims are typed: a sentence is either `figure-backed`, `driver-backed` (points at a computed decomposition), or `unverified-narrative`, and the UI renders the difference; (d) synthesis streams, and citations materialize as verified in-stream because verification runs per-span against an already-materialized fact store, not whole-memo post-hoc. |
| jim eval console in React / standalone OSS eval explorer | Attest's eval surface is internal tooling for a live product with real failure diversity (reconciliation at millions of rows produces a genuinely dense failure taxonomy), not a flat line at 100% over 98 cases, and not a standalone tool fighting Langfuse/Braintrust for adoption. |
| Anything "chat with SEC filings" | Zero overlap. No EDGAR, no filings Q&A. The corpus is municipal operational finance — the least saturated real financial corpus that is still legally accessible. |
| Municipal bonds / EMMA (ToS prohibits automated extraction; $45K/yr feed) | Checkbook NYC ships a sanctioned public API explicitly built for programmatic access, mirrored on NYC Open Data under open terms. USAspending is a free federal API whose own docs describe bulk download. $0, legal, encouraged. |
| DAO treasury (crowded) | OpenGov ships a chat assistant (OG Assist); Trintech ships close agents for corporate ERPs. Nobody ships an auditability-first agentic close on public-sector ledgers, and as a portfolio project we don't need commercial whitespace anyway — we need the skills demonstrated on data nobody can accuse of being toy. |

Why it fits the role better than any alternative considered:

- The target company's **announced-but-not-shipped** agents are reconciliation and
  budgeting/plan-vs-actuals. Attest is exactly those two agents, built end-to-end, plus
  the auditability layer the industry says nobody has. Walking into an interview having
  built the thing on their public roadmap — and having solved the problem their space
  publicly admits is open — is the senior signal.
- The data forces every JD checkbox honestly (see §9 coverage matrix): you cannot do
  plan-vs-actuals on NYC data without structured extraction (budget PDFs), entity
  resolution (vendor name chaos), RAG (procurement rules, budget documents), dense React
  state (millions of rows), and data-contract discipline (five source systems that
  disagree).

## 2. The product

Two-sided, matching the brief: a surface the customer drives, and a fleet doing real work
in the background.

**Customer-facing (the BI-tool-quality interface):**

1. **Close Board** — the month's close as a live checklist: ingestion freshness per
   source, reconciliation status per account/agency, open exceptions, sign-off state.
   Modeled on how controllers actually run a close (tasks → preparers → reviewers), not
   on a chat box.
2. **Ledger** — virtualized, filterable transaction grid over millions of checkbook rows
   (server-side pagination + windowing), with pivots by agency × object code × month.
3. **Flux View** — plan-vs-actuals variance waterfall at agency × unit-of-appropriation ×
   object class, drillable to transactions. Each variance row has an agent-drafted
   narrative whose every figure is hover-verifiable (fact chip → derivation tree → source
   rows → source system link).
4. **Exception Queue** — human-in-the-loop review of agent output: unmatched
   reconciliation items, low-confidence entity resolutions, object-code suggestions.
   Approve/reject with optimistic updates; approvals become labeled data.
5. **Ask** — the conversational layer over all of it, streaming answers with in-stream
   verified citations. Deliberately last in the list: chat is the veneer, the close is
   the product.

**Background fleet (the real work):** see §5.

**Demo scenario (what a recruiter/interviewer sees in 3 minutes):** pick FY2026 Period 9
→ Close Board shows ingestion green, 2 reconciliations red → open the Parks Dept flux →
"Other Services & Charges +18% vs modified budget" → hover the 18% → derivation tree
(actuals sum over 1,204 checkbook rows ÷ modified budget line, both linked) → the
narrative's causal clause is marked `driver-backed` pointing at a vendor-level
decomposition → click through to the vendor, see the entity-resolution trail across three
name variants → open the Exception Queue and approve a pending match, watch the flux
update. No step of that demo is mock data.

## 3. The data (verified access, real messiness)

| Source | What | Scale | Access | Verified messiness |
|---|---|---|---|---|
| Checkbook NYC API + NYC Open Data mirror | Transaction-level spending, contracts, payroll, revenue, budget | Millions of rows/yr, $110B+ budget, FY2010→present | Public API (POST/XML, 20K records/page) + Socrata | Vendor name variants across agencies; contract↔spend linkage gaps; timing vs budget datasets |
| NYC Expense Budget (Open Data) | Adopted / Financial-Plan / Modified budget by unit of appropriation × object code | Updated 3×/yr (Jan/Apr/Jun) | Socrata, open | Plan is periodic while actuals are transactional — the temporal-grain mismatch is itself the realistic FP&A problem |
| NYC Expense Actuals (Open Data) | Agency summary actuals | Annual+ | Socrata, open | An independent aggregate to reconcile our own transaction rollups against — a built-in integrity check |
| NYC budget documents, ACFR, PPB procurement rules | PDFs: supporting schedules, notes, rules | Hundreds of docs | Public | Pure structured-extraction and RAG targets; BetaNYC (Jul 2026) just showed council budget PDFs needed manual liberation |
| USAspending (Files A/B/C vs D1/D2) | Federal account balances & obligations vs award/transaction data | Very large; free bulk API | Public, documented | The linkage between agency financial systems (File C) and award data is a *government-documented* reconciliation failure — billions in unlinked obligations per GAO/IG reports. Real broken reconciliation, public ground truth about what's broken. |

Phase 0 includes a written **data audit** with row counts, join-key coverage rates, and
grain documentation before any agent is built (see §10).

NYC is the flagship tenant; USAspending is the second tenant that proves the platform is
multi-entity and the data contracts generalize.

## 4. The auditability architecture (the standout)

Imported hard lessons from jim, inverted into design:

1. **Fact store first.** Deterministic pipelines (SQL/dbt-style transforms) materialize
   every figure the platform can ever assert: rollups, variances, drivers,
   reconciliation deltas. Each fact carries `id`, `value`, `grain`, `formula`,
   `derived_from[]` (child fact ids), `source_rows` (query + row-count + content hash),
   `source_system`, `as_of`. jim already proved `Fact` with `derived_from`/`formula` is
   cheap; here the derivation tree is the spine, not discarded metadata.
2. **Agents cite, never compute.** Synthesis agents are prohibited from arithmetic. They
   select facts and write prose around them. Every numeric span in output must bind to a
   fact id — the generation protocol emits `⟦fact:abc123⟧42.1%⟦/fact⟧` inline, so
   verification is a lookup + exact match against the store, streamed per-span. This is
   how "citations materialize as verified" becomes architecturally *natural* instead of
   impossible: the check is O(1) per span against materialized truth, not whole-memo
   re-derivation post-hoc.
3. **Typed claims.** Sentences are classified at generation time: `figure` (bound fact),
   `driver` (bound to a computed decomposition fact — e.g. "driven by three Parks
   vendors" binds to a top-k contribution fact), `narrative` (unverifiable color,
   rendered visually distinct and rate-limited per memo). jim's gate guarded arithmetic
   and left the argument naked; Attest types the argument.
4. **Immutable run ledger.** Every agent action (ingest, match, draft, verification
   verdict, human approval) is an append-only event with inputs, model, prompt hash,
   cost, latency. The Trace view renders it. An auditor — or an interviewer — can replay
   any number's history.
5. **Fail states are first-class.** A figure that can't bind → the span renders as a
   violation, the memo ships with a red badge, never silently dropped. (jim's
   refusal-as-first-class 502 + `billed:false` pattern, generalized.)

## 5. The agent fleet

Each agent lists: job, technique (JD checkbox), ground truth, and eval — because an agent
without an eval is a demo.

1. **Extraction Agent** *(structured extraction)* — budget PDFs / ACFR schedules →
   typed tables conforming to the plan data contract. Ground truth: the Socrata budget
   datasets overlap the PDFs, so extraction is scored against known-good rows; held-out
   pages sealed. Eval: cell-level precision/recall.
2. **Entity Resolution Agent** *(fine-tuning target)* — canonicalize vendor names across
   agencies and link contract↔spend↔vendor. Blocking + candidate generation
   deterministic; LLM adjudicates hard pairs; a small fine-tuned model replaces the
   frontier model once approvals accumulate (the Exception Queue is the labeling
   flywheel). Eval: pairwise F1 on a sealed adjudicated set; report cost/latency/quality
   of fine-tune vs frontier — the honest fine-tuning story ("we distilled adjudication
   into a small model and cut cost N×, quality −M pts") beats fine-tuning theater.
3. **Reconciliation Agent** *(the announced-not-shipped agent, #1)* — three real recs:
   (a) our transaction rollups vs NYC's published Expense Actuals; (b) contract commitments
   vs checkbook spend; (c) USAspending File C vs File D award linkage. Deterministic
   matching cascade first (exact keys → normalized keys → windowed amounts); the agent
   only touches the residual: propose matches with typed rationales, classify breaks
   (timing / grain / missing / true exception). Eval: sealed holdout of known matches +
   break-classification accuracy against documented federal linkage failures.
4. **Flux Agent** *(the announced-not-shipped agent, #2)* — plan-vs-actuals narratives
   per agency/period from the fact store, under the §4 protocol. Eval: 100% span-binding
   (hard gate), driver-attribution correctness against computed decompositions, and an
   LLM-judged materiality-selection score with a preregistered rubric.
5. **Policy Agent** *(RAG)* — retrieval over NYC PPB procurement rules + budget notes;
   flags spend patterns that implicate a rule (e.g. split purchases near micropurchase
   thresholds), citing the rule text and the transaction set. Eval: retrieval
   precision@k on a hand-built question set + flag precision on planted-and-sealed cases.
6. **Scout / Tour Guide** *(customer-facing orchestrator)* — the "Ask" surface: routes to
   fact-store queries, flux drill-downs, policy lookups; streams with in-stream verified
   citations. Eval: routing accuracy (this is where M-Clone's semantic-router discipline
   and failure taxonomy transplant directly).

**Inference infra** *(JD checkbox, honest scope):* model-tier routing (small model for
match adjudication and routing, frontier for synthesis), batch pipelines with
checkpointing over millions of rows, prompt/result caching keyed by content hash, cost
ledger per agent per run surfaced in the UI. No GPU cosplay — routing, batching, caching,
and cost observability *are* the applied inference-infra skills the role uses.

## 6. Frontend spec (closing the actual gap)

The gap on record: "no React over data-dense, high-cardinality, changing state — no
virtualization, no query cache, no optimistic updates, no reducer over a live feed."
Attest requires all four for real reasons, which is the point:

- **Virtualization:** the Ledger windows over millions of server-paginated rows
  (TanStack Virtual + keyset pagination); pivot grids virtualize both axes.
- **Query cache:** TanStack Query as server-state spine — normalized caching of facts,
  exceptions, close-state; prefetch on drill-down hover; cache invalidation keyed by
  ingestion watermarks (a new data drop invalidates exactly the affected period/agency
  keys — this is the "sophisticated state management" story to tell in interviews).
- **Optimistic updates:** Exception Queue approvals apply instantly, reconcile on server
  ack, roll back visibly on conflict (two reviewers, same exception — conflict is a
  designed-for state, not an accident).
- **Reducer over a live feed:** the agent event stream (SSE) feeds a reducer that folds
  events into Close Board state, Trace timelines, and in-flight streaming memos with
  citation chips flipping to verified as verdicts arrive.
- **BI-grade views:** variance waterfalls, small-multiple trends per agency, materiality
  heatmap. Dense, keyboard-navigable, no dashboard-template look.

Stack: Next 16 / React 19 / TS strict (continuity with me-2, but new repo, real data).
me-2's TraceView/AgentGraph patterns inform the Trace surface; nothing is copy-pasted
from mock-data bundles (ATOM/cosmos explicitly not counted, not used).

## 7. API & data contracts

- Every route typed: end-to-end `response_model` (FastAPI/Pydantic) or full-TS
  (tRPC/zod) — decision in Phase 1, criterion: whichever produces the cleaner
  OpenAPI→TS codegen story. The jim lesson (4/27 routes typed → `any` everywhere) is
  the negative example this repo exists to answer.
- **Data contracts as artifacts:** versioned schemas for each ingested source
  (checkbook transaction, budget line, award), with contract tests that run on every
  ingest — new data drops that violate the contract quarantine instead of corrupting
  facts. Contract violations are themselves surfaced in the Close Board (ingestion
  amber). This is the "API + data-contract design" JD line made visible in the product.
- Public event schema for agent telemetry (the SSE feed) — versioned, documented,
  consumed by our own UI as its first customer.

## 8. Internal tooling

- **Eval harness:** M-Clone's discipline transplanted — preregistered decision rules
  committed before runs, sealed holdouts dropped by case-id prefix, failure taxonomies
  per agent, and public self-corrections when a harness bug is found. The harness
  measures the product, and we prove we know the difference.
- **Run inspector:** the immutable run ledger (§4.4) browsable per agent — cost, tokens,
  latency, verdicts. This is `lib/ops`/`lib/inspect` from me-2 grown into a real tool.
- **Data audit notebook → page:** the Phase 0 audit published in-product ("what we
  ingested, what didn't join, and why") — messiness documented is senior; messiness
  hidden is junior.

## 9. JD coverage matrix

| JD requirement | Where it lives |
|---|---|
| TS/React, sophisticated state in data-intensive apps | §6 — virtualization, query-cache invalidation by watermark, optimistic concurrency, live-feed reducer |
| BI-tool-quality interfaces | Close Board, Flux View, Ledger pivots (§2, §6) |
| Agentic financial analysis / FP&A / month-end close | The product *is* a close + flux platform (§2) |
| API + data-contract design | §7 — typed routes, versioned source contracts, contract tests, quarantine |
| Fleet of agents | §5 — six agents, customer-facing + background |
| RAG | Policy Agent over procurement rules + budget docs |
| Structured extraction | Extraction Agent over budget PDFs/ACFR |
| Fine-tuning | Entity-resolution distillation with honest cost/quality reporting |
| Inference infra | Tier routing, batch checkpointing, caching, cost ledger (§5) |
| Internal tooling | Eval harness, run inspector, data audit (§8) |
| The unsolved problem: auditability | §4 — the architecture itself |

## 10. Rigor plan, risks, and pre-committed kill criteria

Phase 0 (data audit) must answer, with numbers, before anything else is built:

1. **Join-key coverage:** what fraction of checkbook spend rows link cleanly to budget
   lines (agency × object) and to contracts? If <60% links even after normalization at
   the grain needed for flux, the flux grain coarsens (agency × object class) — decided
   by data, documented, not discovered in week 6.
2. **Non-circularity check (the Oklahoma test):** for object-code suggestion, hold out
   codes and test whether a trivial vendor→code lookup matches staff-assigned codes. If
   lookup accuracy ≥ LLM accuracy, the classification feature is cut and the Exception
   Queue scopes to reconciliation + entity resolution only. Pre-committed.
3. **Budget grain reality:** confirm Modified budget is published at a grain and cadence
   that makes intra-year flux honest; if plan is only 3×/yr, flux compares against the
   latest plan condition with the staleness surfaced in the UI — never interpolated
   silently.
4. **API throughput:** confirm Checkbook API + Socrata can deliver full-FY extracts at
   acceptable rates; fall back to Socrata bulk exports if the XML API is too slow.

Other risks, called now:

- **"Govtech" pigeonhole:** mitigated by framing — the platform is entity-agnostic (data
  contracts + two tenants); NYC is the demo tenant because it's the only $110B enterprise
  whose GL is public. The README leads with the close platform, not the city.
- **Scope:** six agents is a platform, not a weekend. Phasing (§11) makes each phase
  independently demoable; the project is a flagship precisely because time is explicitly
  not the constraint this cycle.
- **Fine-tune payoff uncertainty:** if distillation underperforms, the honest negative
  result (with numbers) is published — in this space, a rigorous negative result is
  itself a portfolio artifact (the M-Clone retraction proved that posture).

## 11. Phasing (each phase ends demoable)

1. **Phase 0 — Data audit & contracts.** Ingest FY2024–FY2026 checkbook + budget +
   actuals; publish the audit (coverage rates, grains, the Oklahoma test). Deliverable:
   the audit page + versioned contracts + fact-store schema.
2. **Phase 1 — Fact store + Ledger + Flux (no agents).** Deterministic pipelines,
   virtualized Ledger, Flux View with derivation-tree hovers on computed variances.
   Already a portfolio piece: BI-grade React over millions of real rows.
3. **Phase 2 — Flux Agent + verified streaming.** The §4 protocol end-to-end: streaming
   narratives with in-stream span verification and typed claims. This is the
   auditability headline demo.
4. **Phase 3 — Reconciliation + Entity Resolution + Exception Queue.** The
   announced-not-shipped agent, the labeling flywheel, optimistic updates.
5. **Phase 4 — Policy Agent (RAG) + Scout + fine-tune distillation.** Fleet complete;
   cost ledger shows the routing story.
6. **Phase 5 — Second tenant (USAspending File C↔D).** Proves the contracts generalize;
   the reconciliation agent meets a government-documented linkage failure at federal
   scale.

## 12. Relationship to existing assets

- **jim-agent** (priority 2, separate): gets its cheap ~50-line win (surface the
  discarded `(start, end)` spans + winning fact id → hover-to-fact) and a cleaned
  README, then is linked from Attest's docs as prior art. No jim code is ported; jim's
  *failure analysis* is §4's design input, which is the better use of it.
- **M-Clone** (priority 3, separate): sanitize/rename per the standing decision; its
  eval discipline and router taxonomy transplant into §8's harness and Scout's evals.
- **me-2**: continues as the personal site; Attest becomes its flagship case study, and
  the overdue `evals-are-the-product.mdx` finally gets its before/after number from
  Attest's own eval history (e.g. the entity-resolution distillation delta).
