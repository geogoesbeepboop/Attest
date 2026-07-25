# Attest Groundwork — Architecture (product + agents) & Eval Layer

*Approved 2026-07-24 after four decision rounds (George + Claude). Living document:
update in-diff when implementation teaches us something. Companion: the 7 anatomy
cards in `docs/agents/`, the boundary parameters in `AUTOMATION_BOUNDARY.md`.*

**Outcome:** The Attest repo goes from docs-only to a wired build monorepo: this spec,
7 agent anatomy cards, AUTOMATION_BOUNDARY.md updated with concrete promotion numbers,
CLAUDE.md rewritten for the build era, and a walking-skeleton monorepo (FastAPI + Next +
contracts codegen + Postgres schemas + agent harness + Flightdeck runner +
gate.sh/evals.sh/CI) green end-to-end with zero product features.

**Non-goals:** No data ingest, no fact-store population, no working agents, no product
UI beyond a skeleton page proving the SSE reducer, no deployment (hosting layout is
decided and recorded; executing it is Phase 1).

**Acceptance evidence:** `./gate.sh` green; `./evals.sh` produces a two-band report from
planted sample cases; CI proves the sealed-holdout decrypt path and a planted
contract-drift failure; a planted ToolBroker-bypass test fails as designed (L0 verifier
proof); all 7 anatomy cards answer all 12 questions (no blanks); fresh-session test — a
new Claude session can answer the twelve questions for any agent from the repo alone.

---

## Context

This executes HANDOFF.md next-step #1: the pre-seeded "eval layer + architecture deep
dive" planning round. Phase 0 is passed and closed; this round turns the locked
doctrines (value thesis, two-band reporting, automation boundary) into buildable
architecture and sets the numbers the boundary document left open. The agent-anatomy
reference (`~/dev/agentic-harness/docs/AGENT_ANATOMY.md`) is the design frame: its
twelve questions become per-agent cards; its three verification surfaces map to repo CI
(build gate), Flightdeck (behavior eval), and Warrant (runtime action gate).

## Target architecture

```mermaid
flowchart TB
    subgraph WEB["apps/web — Next 16 / React 19 / TS strict (Vercel)"]
        UI["Close Board · Ledger · Flux · EQ · Findings · Ask"]
        RED["SSE reducer (versioned event envelope)"]
    end

    subgraph API["apps/api — FastAPI modular monolith (Fly/Railway)"]
        ROUTES["Typed routes (Pydantic response_model)"]
        SSE["SSE endpoint ← Postgres outbox"]
        subgraph AGENTS["agents/ — thin custom loops"]
            HARNESS["Harness: gather→decide→act state machine,\nmax-turns, budgets, escalation states"]
            FLEET["Extraction · EntityRes · Recon · Flux · Policy\nScout (consumer) · Close Copilot (consumer, P3)"]
        end
        BROKER["ToolBroker — single dispatch chokepoint"]
        subgraph PKGS["internal packages, hard interfaces"]
            CORE["core: fact store, span verifier, contracts"]
            WARRANT["warrant: deny-by-default policy,\nmandates, receipts"]
            FD["flightdeck: run ledger, eval runner,\ndrift, COGS"]
            CLR["clearing: metering, double-entry billing"]
        end
    end

    subgraph PG["Postgres (single engine, schema per layer)"]
        S1["staging · facts · labels · run_ledger\nwarrant · flightdeck · clearing"]
    end

    UI --> ROUTES
    SSE --> RED
    FLEET --> HARNESS --> BROKER
    BROKER -->|"policy check + signed receipt"| WARRANT
    BROKER --> CORE
    HARNESS -->|"append-only"| FD
    PKGS --> PG

    subgraph CI["GitHub Actions"]
        GATE["gate.sh: lint · types · fast tests ·\ncontract-drift check"]
        EVALS["evals.sh: two-band report ·\nage holdout decrypt (CI-only key)"]
    end
```

Codegen seam: FastAPI OpenAPI → `packages/contracts` generated TS client; gate fails on
drift (planted failure test proves it).

## Decisions ledger (this round, 2026-07-24 — mirrored in IDEATION.md §0)

| # | Decision | Rationale |
|---|---|---|
| 1 | Modular monolith; Warrant/Flightdeck/Clearing = internal packages, hard interfaces, separate PG schemas | Four-trail separation honest at schema level without distributed-systems cosplay |
| 2 | Backend: FastAPI/Pydantic; frontend Next 16/React 19/TS strict; OpenAPI→TS codegen with CI drift gate | Mirrors target-company environment (Python API under dense React app); data-contract story becomes a visible artifact; AI-infra half is Python-native |
| 3 | Agent substrate: thin custom loop on the Anthropic API, forced tool/structured-output schemas | Loop, max-turns, retries, escalation states are our deterministic code; run ledger written natively (anatomy Q4 owned) |
| 4 | Consumer fleet: Scout + **Close Copilot** (new, ships Phase 3, propose-only, scopes reserved from Phase 1) | Copilot's value needs exceptions + close-state to exist; reserve event/Warrant scopes now |
| 5 | Storage: Postgres only, single engine, SQL transforms in-database | One consistency story for an auditability product; scale fits comfortably |
| 6 | Build lives in this repo as monorepo | Decision trail stays attached to the code it justified — on-thesis provenance |
| 7 | Promotion defaults: **N=200 adjudications, precision ≥98%, M=3 consecutive gates** + per-task override table (e.g. ER auto-merge 99%/N=500; recon windowed auto-clear at defaults) | Blast radius sets overrides; defaults set the floor; achievable at demo label volumes |
| 8 | Error budget: **≤0.5%** of auto-accepted decisions per task type per period found wrong, measured via mandatory 5–10% sampled human audit + downstream detection; breach → automatic fail-closed demotion + Flightdeck postmortem | Tight enough to be credible, measurable at demo volumes |
| 9 | Holdouts encrypted in-repo (age format via pyrage; decrypt key only in CI) | Coding agents physically cannot read holdout cases; versioned with code. (Adjusted from "sops" at build time: no sops/age binaries on the dev host; pyrage is a uv dev-dependency producing standard age files — hermetic, CI-portable, age-CLI-compatible.) |
| 10 | Hosting: full corpus on Fly/Railway (API + PG co-located, ~$5–15/mo), web on Vercel free | "All of NYC, live" headline; George accepted a few dollars |
| 11 | Doctrine: **no persistent agent memory** — durable state = fact store + label store + run ledger only | Kills memory poisoning as a class; anatomy Q6 answered uniformly |
| 12 | Doctrine: **hostile-data posture** — every ingested string (vendor names, PDF text, memos) is attacker-writable; narrative spans sanitized/rate-limited/visually distinct; injection cases planted in every golden set | "Anyone who invoices NYC controls a string in your prompt" |
| 13 | Eval harness: custom pytest-based runner; versioned case files; deterministic graders first; two-band report artifact | Two-band split + promotion-gate logic too nonstandard for OSS frameworks; Flightdeck is itself a portfolio surface |
| 14 | Warrant enforcement = ToolBroker code chokepoint + signed receipts; L0 planted-bypass tests; anatomy cards state plainly it is a code boundary, not a process boundary | Honest monolith story |
| 15 | Events: run-ledger outbox → single SSE endpoint, versioned envelope (`type`, `schema_version`, `run_id`, payload) | UI reducer is first consumer of the public event schema |
| 16 | Model routing table config-versioned in Flightdeck (small = adjudication/routing; frontier = synthesis); per-run budgets (tokens/spend/wall-clock/retries) declared in anatomy cards, enforced by harness, breach → escalation state | Anatomy Q3 + Q9 answerable per run |

## As-built adjustments (2026-07-25, from build + adversarial critic review)

Implementation and a fresh-context critic pass taught us these; each is now
code + tests, recorded here so the spec stays the reference:

- **SSE consumption is broadcast, not competing-consumer:** each connection
  reads the outbox by its own id cursor with `Last-Event-ID` resume; rows are
  never claimed/mutated on read (the first design's `published_at` stamp meant
  two clients would each see half the feed). Retention by age, Phase 1.
- **Receipts are per-run hash chains:** `seq` + `prev_signature` live inside
  the signed payload, so intra-run deletion/reordering breaks `verify_chain`.
  Unknown-tool attempts (the injection case) receipt as scope `<unknown>` —
  every dispatch receipts, no exceptions. A receipt attests authorization;
  execution lands on the run ledger.
- **Loop failure semantics:** a raising step retries up to `max_retries`
  (each attempt ledgered), then transitions to terminal `FAILED` and
  re-raises — no dangling non-terminal runs. Concurrency ceilings bind the
  Phase-2 batch orchestrator, not the single-run loop.
- **Anti-vacuous eval gate:** `evals/cases/manifest.yaml` pins expected suites
  and a minimum guarantee-case count; an empty or missing Band 1 fails loudly
  instead of scoring 100%. Sealed case rows are redacted (hashed ids, no
  expected/actual detail) in the uploaded report so CI artifacts don't leak
  holdout content.
- **Span protocol delimiter rule (binding):** all data-derived strings pass
  `escape_delimiters` before entering prompts/output; smuggled spans degrade
  to inert lookalikes whose numerics fail closed. Golden case added.
- **Import-lint hardened:** resolves relative imports, flags dynamic import
  machinery, and is itself proven against planted violations.
- **CI runs `./gate.sh` verbatim** (one definition of green) plus a planted
  contract-drift step that must fail; holdout encryption is age via pyrage
  (no sops binary dependency); local Postgres on port 5434 (5433 taken on the
  dev host); web gate = typecheck + build (ESLint deferred until a lint
  config earns its place).

## Eval corpus scope & holdout doctrine (2026-07-25, eval-infra round)

Landed in `docs/specs/2026-07-eval-infra-hardening.md`; recorded here because
this file is the binding architecture reference. Decisions 17–22:

| # | Decision | Rationale |
|---|---|---|
| 17 | **Signal split**: a suite is `signal: real` iff its grader's verdict depends on code or data OUTSIDE the case file; otherwise `mechanics`. Only real cases aggregate into a reported band score. Signal governs aggregation ONLY — a mechanics case still blocks Band 1 on failure | `routing_replay` compared two constants authored in the same file and the runner printed `mean=1.000`. A fabricated headline metric inside the eval layer is the exact failure the eval layer exists to catch. A mechanics fixture going red means the runner is broken, which must block hardest of all |
| 18 | **Case provenance**: `authored` \| `recorded` \| `sampled`, with a manifest floor on non-authored guarantee cases that only ever ratchets up | Not synonyms: authored carries no distributional claim; recorded is a bug museum (biased toward known failures); sampled is drawn by a defined procedure from a defined snapshot and is the only kind supporting a statistical claim. Promotion precision is therefore measured over `sampled` holdout cases only |
| 19 | **Band-1 case-authoring doctrine**: once live agents land, Band-1 cases are RECORDED pipeline outputs, not hand-authored strings. Hand-authored strings are L0 component tests | Today's `span_binding` cases prove the verifier detects what we planted. The guarantee we sell — no unbound numeric ever ships — is a property of the pipeline, not the regex |
| 20 | **Run history is a committed JSONL** (`apps/api/evals/history.jsonl`), one line per run; `flightdeck.eval_runs` stays unwritten until Phase 1a has a deployed environment | The CI evals job has no Postgres service and Actions has no persistent DB, so a DB writer needs infra that does not exist. JSONL is durable, diffable, reviewable, works offline, and puts eval history in the same audit trail as the code — the product's own thesis applied to itself |
| 21 | **`dataset_version` versions the CASE FILE; `snapshot_id` versions the DATA** — previously conflated. Format `{corpus}-fy{years}-{iso8601Z}-{sha256[:12]}` over a canonical manifest (per source: dataset id, publication_date, row count, sha256 of raw bytes), stored at `evals/snapshots/<id>.json` — manifest only, never the data | The budget dataset republishes ~3×/year and Checkbook is live. A case file that does not pin bytes is not reproducible, so its version string is decoration |
| 22 | **Holdout axis = held-out fiscal year.** Golden FY2024–25 + FY2026 for agencies 846/056 only; sealed holdout FY2026 all other agencies; rotation on each year close | A random split is not a holdout when cases are near-duplicates. 846/056 FY2026 were published in `phase0/kill_test_report.md` before the seal existed, so sealing them would be theatre. FY2027 is in-progress and invalid for close semantics. See `holdouts/README.md` |

Also recorded that round: the Phase-0 Parks expense-side figure (~98.9%) does not
reconcile with the per-category rows the report itself prints (they derive
99.13%; NYPD reconciles exactly at 99.79%). The verdict is unaffected — both are
far above the 60% threshold — but the figure is not derivable from committed
data. Open item carried into Phase 1a; eval case `cov-parks-fy2026-expense-side`
pins the derived value so the definition stays falsifiable.

## Deliverables & steps

### 1. Documents (commit first — spec travels with the diff)
- `docs/specs/2026-07-groundwork-architecture.md` — this document.
- `IDEATION.md §0` — this round's decisions appended with date.
- `AUTOMATION_BOUNDARY.md` — open parameters filled: N/M/threshold defaults, per-task
  override table, operational error-budget definition.
- `docs/agents/<name>.md` × 7 — twelve-question anatomy cards for extraction,
  entity-resolution, reconciliation, flux, policy, scout, close-copilot. Each card
  carries: Warrant scopes, budgets (Q9), boundary tier per action, golden-set + holdout
  plan, escalation states. No blanks — a blank is an assigned design hole with an owner
  note.
- `CLAUDE.md` rewrite — build-era repo map, invariants, gate/eval commands, read order.

### 2. Monorepo scaffold
```
apps/api/           FastAPI, uv, src layout (house conventions)
  src/attest/       core/ (facts, contracts, span verifier stub)
                    warrant/  flightdeck/  clearing/   (packages, hard interfaces)
                    agents/harness/ (loop state machine, ToolBroker, ledger writer)
                    events/ (envelope schema, outbox, SSE route)
apps/web/           Next 16 / React 19 / TS strict, skeleton page + SSE reducer
packages/contracts/ generated TS client (openapi-typescript) + drift check
infra/              docker-compose (Postgres)
holdouts/           encrypted eval holdouts (age format; CI-only key)
docs/               specs/, agents/, adr/  (+ existing IDEATION/HANDOFF/phase0)
```
- Postgres schemas migrated from the start: `staging`, `facts`, `labels`, `run_ledger`,
  `warrant`, `flightdeck`, `clearing`. Alembic for migrations.
- Fact table shape per IDEATION §4.1 (`id, value, grain, formula, derived_from[],
  source_rows, source_system, as_of`) — schema only, no population.

### 3. Agent harness skeleton (library + L0 tests, no live agents)
- Thin loop: explicit state machine (gather → decide → act), `max_turns`, budget
  ceilings, typed escalation states enum; every transition appends to `run_ledger`.
- ToolBroker: the only dispatch path; consults Warrant policy (deny-by-default), emits
  signed receipt rows. **L0 planted-failure test:** an agent attempting a tool not in
  its mandate must be denied and receipted; a bypass of the broker must be caught by
  the architecture test (import-linting the boundary).
- Span-binding emitter stub: `⟦fact:id⟧value⟦/fact⟧` protocol types + verifier
  interface (real verification lands Phase 2).

### 4. Flightdeck runner skeleton
- pytest-based eval runner; case files versioned YAML with case-id scheme (holdout =
  sealed id-prefix, encrypted).
- Two-band report artifact: Band 1 (saturating guarantees — pinned, regression
  **blocks** merge), Band 2 (climbing judgment — trends, drift quarantines a route).
  Emitted by `evals.sh`, uploaded from CI.
- Planted sample cases (one per band) prove the mechanics before any real agent exists.

### 5. Gates & CI
- `gate.sh`: ruff + mypy + pytest(fast) + contract-drift check + web lint/types/build.
- `evals.sh`: eval runner + two-band report; holdout decrypt only when CI key present
  (locally: golden set only, prints "holdout sealed — skipped", never silently green).
- GitHub Actions: gate blocks merge; evals job runs both bands; planted failures
  verified once, then kept as tests documenting the verifier works.

## Verification (end-to-end)
1. `docker compose up -d db && ./gate.sh` — green on fresh clone.
2. `./evals.sh` — emits two-band report from planted cases; without CI key, prints
   "holdout sealed — skipped".
3. Planted contract drift (edit a Pydantic model, skip regen) → gate fails; regen →
   green.
4. Planted broker bypass test → denied + receipt row present in `warrant` schema.
5. Fresh-context check: adversarial critic subagent reads only the diff + spec and
   attempts to answer all twelve anatomy questions for two agents from repo contents
   alone; verdict goes in the evidence packet.

## Proposed next contract (Phase 1)
**Outcome:** FY2024–26 checkbook + budget + actuals for full corpus ingested through
versioned data contracts into the fact store; Ledger (virtualized grid) and Flux View
(derivation-tree hovers) live over real facts; deployed to Fly/Railway + Vercel.
**Non-goals:** no agents, no Exception Queue, no Ask.
**Acceptance:** contract violations quarantine + surface amber; rollup facts reconcile
against published Expense Actuals; demo URL serves the Parks capital-vs-expense story
from the kill test.
