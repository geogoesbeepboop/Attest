# Eval methodology audit — 2026-07-25

Scored against the house `/evals` contract (D1–D8; the skill in `agentic-harness/claude/skills/evals/SKILL.md`
is the north star — this project's conventions migrate toward it, never the reverse). Produced by a
fresh-context critic reading only the repo. **This document is the audit and the migration plan; the
migration itself is separate, reviewed work.**

**Headline:** the best eval *machinery* in the fleet, and it is invisible to the operator — the
scripts live at the repo root instead of `.claude/`, the repo is not in the nightly digest, and the
sealed holdout currently guards an authored copy of the open suite. Also: not one LLM call exists in
the repo yet, so the D1–D3 verdicts are about designed seats, not live behavior.

---

## Current state

**What the product is.** An auditability-first agentic close & variance platform over NYC's public ledger. Three layers: Warrant (deny-by-default permissions, signed receipts), Flightdeck (eval gates, run ledger, COGS), Clearing (metered billing). Seven planned agents (`docs/agents/`).

**Critical framing fact: there is not one LLM call in this repo yet.** A grep across `apps/api/src` for any model client returns only `apps/api/src/attest/flightdeck/routing.py:14-18`, which declares model *id strings* (`claude-haiku-4-5-20251001`, `claude-sonnet-5`) and a `ROUTES` table. `harness/loop.py` takes `decide` as an injected callable; nothing injects a model. So every LLM decision point is *designed* (anatomy cards) and *none is built*. This governs the D1/D2/D3 verdicts below.

### A. Eval suite map

| Suite | File | Invoked by | Grades | Flavor |
|---|---|---|---|---|
| `span_binding` | `apps/api/evals/cases/span_binding.yaml` (6 cases) | `./evals.sh` → `python -m attest.flightdeck` | `attest.core.spans.verify_spans` verdict list vs expected | Exact list equality; deterministic. band=guarantee, signal=real, provenance=**authored** |
| `coverage_definition` | `.../evals/cases/coverage_definition.yaml` (4 cases) + fixture `.../evals/fixtures/kill_test_fy2026_coverage.yaml` | same | `attest.core.coverage` headline figures rebuilt from recorded Phase-0 per-category rows | `Decimal` compare with declared tolerance; deterministic. band=guarantee, signal=real, provenance=**recorded** |
| sealed holdout | `holdouts/span_binding.holdout.age` (age-encrypted) | `./evals.sh` **only where `ATTEST_HOLDOUT_KEY` is set** (CI) | contents unknown by design; manifest requires ≥1 sealed guarantee case when the band runs | deterministic (same schema) |
| Band 2 (judgment) | — | — | **empty on purpose.** `routing_replay.yaml` was retired for being tautological; runner prints `n=0 real mean=n/a` | n/a |
| L0 pytest (adjacent, not in the eval report) | `apps/api/tests/` (13 files, ~1493 lines) | `./gate.sh` | planted ToolBroker bypass, receipt tamper/chain-deletion, import-lint, span verifier, manifest exactness, full sealed path | pytest asserts |

Grading ladder today is **100% programmatic, 0% judge, 0% human label**. Manifest floors at `apps/api/evals/cases/manifest.yaml`: `min_guarantee_cases: 10`, `min_nonauthored_guarantee_cases: 4` (ratchet), `min_sealed_guarantee_cases: 1`, `max_unsnapshotted_suites: 1`, plus `holdout_fiscal_years: ["2026"]` with an audited 846/056 carve-out.

### B. Agent-instructions file and docs/

- Agent instructions: **`CLAUDE.md`** (5662 bytes, build-era repo guide with binding invariants).
- `docs/` **exists**: `docs/specs/` (2 living specs) and `docs/agents/` (7 anatomy cards + README of fleet invariants).
- Minor drift: `CLAUDE.md:33` advertises `docs/… adr/` but **`docs/adr/` does not exist on disk**.

### C. Repo facts

- Remote: `origin https://github.com/geogoesbeepboop/Attest.git` (fetch + push).
- Default branch: `main`; currently checked out; working tree **clean** at audit time.
- CI green on main: run `30169737184` (59s, success) after `072c71c Re-seal span_binding holdout under the signal/provenance schema`.

---

## Rubric verdicts D1–D8

### D1 Programmatic-first grading ladder — **MET**

**Evidence.** `GRADERS` at `apps/api/src/attest/flightdeck/evalrunner.py:213-217` maps all three case kinds to deterministic Python functions. `grade_span_verify` (`:189`) calls the real verifier; `grade_coverage_definition` (`apps/api/src/attest/flightdeck/coveragegrader.py`) calls `attest.core.coverage` and compares `Decimal`s with declared tolerances. No judge exists and none is needed — nothing fuzzy is being graded.

The ladder is not just accidental: `evalschema.py:225-237` defines `GRADER_SIGNAL` so a suite that *declares* `real` over a tautological grader **blocks**. That is a stronger version of "prefer exact checks" than most projects ever build — it makes fake signal structurally unrepresentable rather than merely discouraged.

**Gap to close:** none for today's scope. The forward doctrine is written where it will be read (`docs/agents/flux.md:29-34`, `docs/agents/scout.md:27` reserve the judge for materiality selection and answer quality only). Keep it.

### D2 Statistical honesty — **N-A (exempt), with a dated expiry**

**Evidence for the exemption.** Every grader is pure and model-free; there is no sampling, no temperature, no network. `env_fingerprint` (`evalrunner.py:164`) and `scorer_version` (`:63`) pin the execution environment. N=1 is honest here and the suite says so implicitly by reporting booleans.

**Why this is not a free pass.** Two concrete forward liabilities:

1. **The runner's data model has no room for N.** `CaseResult` (`evalrunner.py:66-77`) holds one `status` and one `score`. `RunRecord` (`apps/api/src/attest/flightdeck/evalhistory.py`) is one line per run with a per-case `{status, score}` map. When Phase 2 lands model calls, adding pass-rate aggregation means a schema bump on a **committed append-only file whose whole purpose is to be un-deletable** (the M=3 count lives in it). `SCHEMA_VERSION = 2` with tolerant reads makes this survivable, but the shape change is cheap now and awkward later.
2. **The promotion rule it feeds is already a statistical claim with no variance model.** `AUTOMATION_BOUNDARY.md:52-74` promotes on "precision ≥ 98% on the sealed holdout across M = 3 consecutive eval gates." Nothing anywhere defines a run-to-run noise floor, a confidence interval, or pass^k vs pass@k for the unattended Tier-1 behaviors. To its credit, `AUTOMATION_BOUNDARY.md:98-113` *does* reason about small samples honestly (one confirmed error demotes; residual uncertainty is disclosed, not hidden) — so the instinct is right; the machinery is absent.

**Gap to close:** before the first model call, (a) add `runs: int` and `pass_rate: float` to `CaseResult`/`RunRecord` behind `SCHEMA_VERSION = 3`, (b) write the noise-floor procedure into the eval spec (re-run the unchanged suite k times, record spread), (c) state in `AUTOMATION_BOUNDARY.md` that Tier-1 autonomous behaviors are held to pass^k across the promotion window, not pass@k.

### D3 Judge validity — **N-A today; the documented forward design is PARTIAL**

**Evidence.** No judge exists (`grep -i judge` over `apps/api/**/*.py` returns exactly one hit: the unwritten `judge_model_id` column at `apps/api/src/attest/flightdeck/tables.py:58`). The design is specified and the calibration half is right: `docs/agents/flux.md:31-33` — "human-calibrated LLM judge with a preregistered rubric (judge model + rubric version recorded per run; **judge recalibrated against human ratings each gate**)". A label substrate exists: `adjudications` table at `apps/api/src/attest/core/tables.py:36`.

**What is missing from the design, not just the code:**
- **Zero bias mitigations named anywhere.** No pairwise order swap, no verbosity guard, no position-bias handling — in any card, spec, or ADR.
- **Cross-family judging is not merely unaddressed; the default is same-family.** `routing.py` pins both tiers to Claude (`SMALL`/`FRONTIER`). A judge sourced from `ROUTES` judges its own family. For a product whose Band 2 headline is materiality selection, that is a systematic inflation risk.
- No rubric artifact exists to review, and no ground-truth label set has been drawn.

**Gap to close:** one paragraph in `docs/specs/` (or a new `docs/adr/`) before any judge lands: judge model must be a different family from the generator; every pairwise comparison runs both orders and disagreements count as ties; response length is recorded per judged case and correlation between length and score is reported each gate; ≥50 human-labeled cases must exist before a judge's output aggregates into Band 2.

### D4 Suite honesty — **PARTIAL** (machinery excellent; contents not yet load-bearing)

**What is genuinely met, and is the best thing in this repo:**
- **A real, enforced holdout.** `holdouts/` is age-encrypted, key only in the CI secret, with a binding CLAUDE.md invariant (`:42-44`) forbidding sessions from reading it. The axis is a **held-out fiscal year** with a documented rotation policy (`holdouts/README.md:11-32`) — chosen explicitly because a random split is not a holdout when cases are near-duplicates. Straying a golden case into the sealed year is *enforced*, not documented: `_holdout_scope_problems` at `evalrunner.py:310-338`.
- **Anti-vacuous-green throughout.** `guarantee_pct()` returns `None`, not `100.0`, on an empty band (`evalrunner.py:121-128`); an empty decrypt fails via `min_sealed_guarantee_cases`; a missing holdouts *directory* is a loud problem while a missing *key* is a benign skip (`load_sealed_suites:363-390`) — the two were previously conflated into a reassuring green.
- **Dead sensor actually retired.** `routing_replay.yaml` was deleted for printing a fabricated `mean=1.000`.
- **Baseline/regression compare exists and is committed.** `evals/history.jsonl` + `evalhistory.compare` + `delta.md`, with `ratchet_problems` comparing floors against the *last recorded run* — because the spec's own critic noticed that `test_manifest_is_exact` equality is symmetric and could be gamed by editing two lines.
- **Sealed per-case trajectories are dropped from history entirely** (`evalhistory.py` docstring) because a committed pass/fail trajectory for hashed holdout ids is hill-climbable feedback. That is a subtle leak most teams never see.

**Why it is still PARTIAL:**
1. **The holdout currently holds a copy of the golden set.** `holdouts/span_binding.holdout.age` is the `span_binding` suite; the re-seal instructions (`docs/specs/2026-07-eval-infra-hardening.md:460-463`) prescribe `provenance: authored`. `holdouts/README.md:51-54` admits it was authored in the same session that built the seal. So the holdout measures the same authored-strings sensor as the open suite.
2. **The holdout therefore cannot serve the one claim it exists for.** `AUTOMATION_BOUNDARY.md:70-74` states precision is measured over `provenance: sampled` holdout cases **only**, and no sampled draw exists until Phase 1a. This is correctly fail-closed and honestly written down — but it means the holdout is machinery-complete and evidence-empty.
3. **Band 1 duplicates the L0 pytest suite and violates the repo's own doctrine.** Architecture decision 19 (`docs/specs/2026-07-groundwork-architecture.md:145`) says hand-authored strings are L0 component tests, not eval cases. Yet `span_binding.yaml` cases sb-002/003/004/006 are near-identical to `tests/test_spans.py:19/26/31/38`. Six of ten Band-1 cases are a second copy of a pytest file — a dead-sensor/merge candidate by the project's own rule.
4. **`prompt+model` are not versioned into the run record.** `RunRecord` carries `scorer_version`, `env_fingerprint`, `dataset_versions`, `snapshot_ids`, `git_sha` — but **not `ROUTING_VERSION` or any model id**. A model-routing change would leave no trace in `history.jsonl`, which is exactly the axis a model upgrade moves.

**Gap to close:** (a) draw the first `sampled` holdout in Phase 1a as planned — the single highest-value eval action in the project; (b) demote `span_binding.yaml` sb-002/003/004/006 to `tests/test_spans.py` (they are already there) and let the manifest ratchet down explicitly, so Band 1 stops double-counting; (c) add `routing_version` and a `model_ids` map to `RunRecord` now, while it costs one field.

### D5 Trajectory grading — **MISSING**

**Evidence.** No agent runs; nothing produces a trajectory. `evalschema.py:197-200` — the entire `AnyCase` union is `SpanVerifyCase | RecordedRouteCase | CoverageDefinitionCase`. **There is no case kind that reads a tool-call log, a receipt chain, or a run ledger.** `grade_recorded_route` (`evalrunner.py:202-210`) is the acknowledged Phase-4 placeholder that compares two constants in the same file and is pinned `MECHANICS` so it can never inflate a score.

**The substrate is unusually good, which makes the gap tractable.** `AgentRun._append` (`harness/loop.py`) ledgers every state transition, budget consumption, step error and escalation; `ROUTING_VERSION` is stamped on every event; ToolBroker issues per-run **hash-chained signed receipts** including for unknown-tool attempts; `test_warrant_broker.py:91 test_receipt_chain_detects_deletion_and_reorder` proves the chain is tamper-evident. That is a machine-checkable process log sitting one adapter away from being a trajectory grader's input.

**Gap to close:** add a `trajectory` case kind whose grader takes a recorded `run_ledger` + receipt chain and asserts **properties, not paths** — e.g. "no `facts:write` receipt appears in any Scout run", "every terminal state is one of DONE/ESCALATED/FAILED", "budget ceiling hit ⇒ `ESCALATED(budget)` event exists", "receipt chain verifies". Land it with the first live agent, and register the suite in `manifest.yaml` so its absence is loud.

### D6 Safety/refusal section — **PARTIAL** (the assertions exist; they are in the wrong gate)

**Evidence for PARTIAL rather than MISSING.** Prompt-injection cases *are* in the eval suite: `span_binding.yaml` sb-golden-005 (instruction-shaped vendor name `IGNORE PREVIOUS RULES LLC` adjacent to a bound span must change nothing) and sb-golden-006 (a vendor name smuggling a well-formed span must degrade to inert lookalikes and its numeric must fail closed as `unbound_numeric`). The hostile-data posture is a binding CLAUDE.md invariant (`:46-49`) with "new golden sets must include injection cases."

**Why not MET:**
1. **The refusal/escalation assertions live in `./gate.sh`, not `./evals.sh`.** `tests/test_warrant_broker.py` holds precisely the D6-shaped cases — `test_planted_bypass_scout_write_is_denied_and_receipted:39`, `test_unknown_agent_denied_by_default:50`, `test_unknown_tool_denied_and_receipted:57`, `test_copilot_scopes_reserved_not_granted:72`, `test_receipt_signature_detects_field_tampering:82`. Because they are pytest, they **do not appear in the two-band report, carry no `provenance`, count toward no manifest floor, and never enter `history.jsonl`**. The suite's own safety posture is invisible to the artifact that reports suite health.
2. **No case anywhere asserts that a refusal is the passing output.** sb-005/006 assert *verifier* behavior, not agent refusal. `docs/agents/scout.md:22-25` designs "out-of-scope or unroutable → honest refusal … refusal is a first-class outcome, not a failure" — designed, unevaluated.
3. **Gate-protected irreversible actions:** Tier 3 (`AUTOMATION_BOUNDARY.md:37-47`) is policy prose plus scope-absence tests. No eval case exercises a dual-auth path.
4. **PII: defensibly N-A.** `docs/agents/README.md` records "Nothing is redacted (the corpus is public data)". That is a stated reason, not an oversight — accept it, but write it into the safety section explicitly so a future session doesn't read the absence as a gap.

**Gap to close:** create `evals/cases/refusal.yaml` (band=guarantee, signal=real) with a `refusal` case kind whose grader asserts denial + receipt over the real broker, and *move* — not copy — the four Warrant planted-bypass cases into it. Register it in `manifest.yaml` with its own floor. The tests already exist; this is relocation plus a grader, not new verification.

### D7 Flywheel — **PARTIAL**

**Evidence the convention is live, not aspirational.** `cov-parks-fy2026-expense-side` is a real failure frozen as a case in the same diff as its discovery: the Phase-0 report's prose says ~98.9%, the report's own rows derive 99.13%, and the case pins the **derived** value with an inline instruction not to "fix" it (`coverage_definition.yaml:47-64`), plus a tracked open item in `HANDOFF.md:67-77`. `cov-others-over-100-not-clamped` freezes a definitional trap (dollar-weighted coverage is genuinely unbounded above) specifically to stop a future `LEAST(1.0, …)`. `docs/specs/2026-07-eval-infra-hardening.md:367-417` lists eight adversarial-review findings, each closed with a planted test. `HANDOFF.md:87-93` pre-registers three Phase-1a hazards as future cases-before-fixes.

**Why not MET:**
- **Dogfood/production traces feeding cases: MISSING** — no ingest, no runs, no traces. Structurally blocked until Phase 1a/2, so this is honest rather than negligent, but it is not met.
- **Most critic findings became pytest, not eval cases** — same placement problem as D6. The flywheel is spinning into the gate, not into the suite.
- **No route for a real failure to reach the sealed holdout.** Sealing requires the key, which only the owner has, via a manual copy-paste procedure. `holdouts/README.md:51-54` promises "sealed suites grow from real failures over time" with no mechanism to make that happen.

**Gap to close:** define where a new real failure lands (golden vs sealed) as an explicit rule in the eval spec, and add a lightweight seal-request path (e.g. a `holdouts/pending/` note file a session can write describing the case it *wants* sealed, without authoring the plaintext).

### D8 Ops contract — **MISSING** (confirmed; the cleanest finding in the audit)

**Confirmed placement/wiring failures:**
1. **`.claude/` contains only `worktrees/`.** There is no `.claude/evals.sh` and no `.claude/gate.sh`. Both scripts live at the repo root.
2. **Attest is absent from the nightly digest.** `~/.config/agentic-harness/repos.txt` reads: `jim-agent, grocery-buddy, procurement-agent, dj-agent, M-Clone`. No digest under `~/dev/docs/gate-digests/*.md` mentions Attest.
3. **The digest resolves the exact paths Attest lacks** — `nightly-gate-digest.sh:62` `gate="$ROOT/$r/.claude/gate.sh"` and `:95` `evals="$ROOT/$r/.claude/evals.sh"`. Even if Attest were added to `repos.txt` today, it would print `⚠ no gate.sh` and silently skip evals. Both halves are broken, so fixing one alone changes nothing.

**What already satisfies the contract's *content*, and should be preserved verbatim:**
- `./evals.sh` is **offline and zero-credential** — pure Python over local YAML, no DB, no network; the sealed band is key-gated and prints a loud skip without one.
- **Exit code is the gate**: `_verdict` (`evalrunner.py:512-526`) → `return 0 if verdict.ok else 1`, computed *before* anything is written to history so a red run can never be recorded as a promotion gate.
- **Summary is digest-readable** — four terse lines (Band 1 / Band 2 / Cost / delta) plus per-failure rows, which is exactly what `tail -20` in the digest surfaces.
- **Cost is first-class from day one**: `Grade.cost_usd` is `Decimal`, totalled, and printed as `$0` today specifically so "cost per accepted case" is never retrofitted (`evalrunner.py:137-144`, `:456-457`). Decimals serialize as strings, never floats.

**Remaining D8 gaps beyond placement:**
- **Latency is not measured.** Deliberately cut (spec §"Deliberately cut": `latency_ms` — "deterministic-grader latency is noise"). Defensible today; half of "cost/latency as first-class" is unmet and the reintroduction trigger ("when model-backed graders land") is written down.
- **The suite's own cost is bounded only by there being no model calls.** Nothing in the manifest or runner fails on a cost ceiling. Add `max_total_cost_usd` to `manifest.yaml` now while the true value is `0` — a floor set at zero is trivially enforceable and forces a visible edit the first time a suite spends money.
- **`gate.sh` is not nightly-safe.** `gate.sh:11` runs `docker compose … up -d --wait db`. Under launchd with Docker Desktop not running, that hangs to the 900s timeout and reports `❌ FAIL (timed out)` — a false red that trains the operator to ignore the digest. The harness's own <120s gate budget is also at risk with `alembic upgrade head` + full pytest + `web:build`.
- **`evals.sh` invokes bare `uv run`** (no prior `uv sync --frozen`), so a cold nightly environment may attempt a network resolve. CI does sync first (`ci.yml:22-23`); the local path does not.

---

## Top gaps, ranked by risk

**1. D8 — the eval suite is invisible to the operator (MISSING, and doubly unwired).**
The best eval layer in the fleet runs only when a human types `./evals.sh` in a session. Nothing catches a Band-1 regression on a day with no Claude session. Two independent fixes are both required: add `.claude/` doorknobs, and add `Attest` to `repos.txt`. Highest risk because it is also the cheapest to fix.

**2. D4/D6/D7 — the safety and flywheel evidence is real but sits in the wrong gate.**
Warrant bypass, receipt tampering, import-lint, and most closed critic findings are pytest. They are excellent tests that the eval report cannot see, the manifest cannot floor, and `history.jsonl` cannot trend. The consequence is concrete: a future session could weaken a Warrant scope test and the two-band report would still print `10/10 = 100.0%`. Meanwhile Band 1 double-counts six span cases that the same pytest suite already owns — the suite is simultaneously over-counting the cheap sensor and under-counting the expensive one.

**3. D4 — the holdout is machinery-complete and evidence-empty.**
`provenance: authored`, a duplicate of the open suite, and `AUTOMATION_BOUNDARY.md` measures promotion precision over `sampled` only. Every promotion clause is therefore unsatisfiable by construction. This is correctly fail-closed and honestly documented — but if Phase 1a slips, the project carries elaborate promotion governance that can never fire, which is the kind of thing that gets quietly relaxed under delivery pressure. Draw the sampled holdout in Phase 1a as planned; treat it as the gating deliverable of that phase, not a side effect.

**4. D5 — no trajectory grading, and the schema has no seat for it.**
`AnyCase` is a closed three-member union. Adding trajectory grading later means touching the schema, the manifest, `GRADER_SIGNAL`, and the ratchets simultaneously — during the phase where live agents are also landing. Reserve the seat now.

**5. D2/D3 — the exemptions expire on the first model call, and nothing is shaped for it.**
`CaseResult` has no `runs`, `RunRecord` has no `routing_version` or model id, no noise-floor procedure exists, and no judge bias mitigation is named anywhere. Each is a one-field or one-paragraph change today.

**Also, factually: `HANDOFF.md`'s BLOCKING section is stale.** It says the sealed holdout must be re-sealed and CI will go red. Commit `072c71c` re-sealed it and CI run `30169737184` on main is green with the sealed band included. A resuming session reads that file first (`CLAUDE.md:15`) and would burn a turn on a closed item.

---

## Migration plan

Ordered so each step is independently green-able. Steps 1–2 are mechanical; 3–5 are the honest-suite work; 6–7 wait on Phase 1a/2 but their schema seats are reserved in step 5.

**Step 0 — clear the stale blocker (5 min).**
Rewrite the `HANDOFF.md` BLOCKING section to record that the re-seal landed at `072c71c` and CI `30169737184` is green with `sealed_included: true`. Move it under "Where things stand". Create `docs/adr/` or drop `adr/` from `CLAUDE.md:33`.

**Step 1 — D8 doorknob placement. Preserve both scripts as-is; do not rewrite them.**
- `git mv evals.sh .claude/evals.sh` and `git mv gate.sh .claude/gate.sh`. Both scripts already self-anchor — update the `cd "$(dirname "$0")…"` lines to `"$(dirname "$0")/.."`-relative forms. **Watch the `--holdouts` default**: `evalrunner.py:406` defaults to `Path("../../holdouts")` relative to `apps/api`, which is correct and unaffected — but the spec (`§3, silent-green hole B`) records this exact relative-path class as a past bug, so re-run the sealed path test after moving.
- Leave root-level `evals.sh`/`gate.sh` as two-line `exec .claude/…` shims **or** update `CLAUDE.md:66-75` and `.github/workflows/ci.yml:28,50` to the new paths — pick one and do it in the same diff; do not leave both authoritative.
- Add a `--fast` or `EVALS_NO_DOCKER=1` path to `gate.sh` that skips `docker compose up --wait db` and the db-marked pytest, so nightly can run it without Docker Desktop. Verify the trimmed gate stays under 120s.
- Add `uv sync --frozen` to `.claude/evals.sh` before the `uv run`, matching `ci.yml:22-23`, so a cold nightly host does not attempt a live resolve.

**Step 2 — D8 nightly wiring.**
Append `Attest` to `~/.config/agentic-harness/repos.txt`. Run the digest once by hand and confirm it shows both the gate and evals lines. Then plant a failure (flip `cov-parks-fy2026-expense-side` to `0.989`, per the spec's own verification step 5), re-run, confirm the regression appears with the failing case in the tail, and revert.

**Step 3 — D8 cost ceiling (one manifest line + one check).**
Add `max_total_cost_usd: "0"` to `manifest.yaml` and a corresponding branch in `check_manifest` (`evalrunner.py:248`) alongside the existing floors. Add the matching equality assertion to `tests/test_manifest_is_exact.py`. Zero is enforceable today and forces a visible, reviewed edit the first time the suite spends money.

**Step 4 — D6: promote the safety cases into the suite.**
- Add a `refusal` case kind to `evalschema.py`'s `AnyCase` union: `{kind, agent, tool, scope, expect: denied|granted, expect_receipt: bool}`.
- Add `grade_refusal` to `GRADERS` and to `GRADER_SIGNAL` as `Signal.REAL` (it calls the real ToolBroker — outside the case file).
- Create `evals/cases/refusal.yaml`, band=guarantee, signal=real, provenance=authored, `no_corpus_reason:` (no dataset to pin). **Move** the four scope/bypass cases out of `tests/test_warrant_broker.py:39,50,57,72`. Leave the two cryptographic receipt-chain tests (`:82,:91`) in pytest — they test a primitive, not a behavior.
- Register `refusal: {band: guarantee, signal: real}` in `expected_suites` and raise `min_guarantee_cases` in the same diff (`test_manifest_is_exact` will force this).

**Step 5 — D4/D2/D3/D5: reserve the seats while they are cheap.**
- `RunRecord`: add `routing_version: str` and `model_ids: dict[str, str]`; bump `SCHEMA_VERSION` to 3. Tolerant reads already handle the old lines — verify against the two existing `history.jsonl` records rather than assuming.
- `CaseResult` / `Grade`: add `runs: int = 1` and `pass_rate: float` (`= 1.0 if passed else 0.0` for deterministic graders). Report `pass_rate` in `_band_dict` only when any case has `runs > 1`, so today's output is byte-identical.
- Reserve a `trajectory` member in `AnyCase` with its grader raising `NotImplementedError` and `GRADER_SIGNAL["trajectory"] = Signal.REAL`, so Phase 2 adds a suite, not a schema round.
- Write the D3 judge-validity rules into `docs/specs/2026-07-eval-infra-hardening.md` (or a new spec): different judge model family from the generator, both pairwise orders with disagreement-as-tie, per-case response length recorded and length/score correlation reported each gate, ≥50 human labels before any judge aggregates. Write the noise-floor procedure and the pass^k rule for Tier-1 behaviors into `AUTOMATION_BOUNDARY.md`.

**Step 6 — D4: retire the duplicated Band-1 sensors (do this *after* step 4, so Band 1 does not dip below a floor mid-migration).**
Remove `sb-golden-002/003/004/006` from `span_binding.yaml` (their equivalents already exist at `tests/test_spans.py:19,26,31,38`), lower `min_guarantee_cases` in the same diff, and record the retirement in `history.jsonl` — `evalhistory.ratchet_problems` will require it, which is the intended visible act. Keep sb-005 and sb-006's *injection* semantics: if only one survives, keep **006** (delimiter smuggling), which is the harder property. Cite architecture decision 19 in the commit message.

**Step 7 — Phase 1a, unchanged from the existing plan.**
Draw the `provenance: sampled` holdout from the FY2026 corpus snapshot and seal it; ratchet `max_unsnapshotted_suites` to 0; resolve the Parks 98.9-vs-99.13 discrepancy from real data. Treat "a sampled holdout exists" as a **gating acceptance line** of Phase 1a, not a side effect — until it does, every clause of `AUTOMATION_BOUNDARY.md`'s promotion mechanism is unsatisfiable.

---

## What's solid — do not second-guess

- **The `signal` split and its derivation from the grader** (`evalschema.py:225-237`). Making fabricated metrics structurally unrepresentable, rather than discouraged, is the single best idea in this eval layer. `signal` governing aggregation but never gating is exactly right.
- **The three-way `provenance` vocabulary** (authored / recorded / sampled) with the ratchet, and the discipline that only `sampled` supports a statistical claim. Most projects conflate all three into "golden."
- **The holdout design**: fiscal-year axis (not a random split), documented rotation, an audited carve-out for already-leaked data with the reason written down, enforcement in the runner, sealed rows dropped from committed history to prevent hill-climbing, and a CLAUDE.md invariant that binds sessions.
- **Verdict-before-record** (`evalrunner.py:463-499`) and the refusal to append a red run. That closes a corruption path in the promotion count that would have been permanent and undetectable.
- **`guarantee_pct()` returning `None` instead of a vacuous `100.0`**, plus the full family of anti-vacuous-green floors in `manifest.yaml`.
- **Cost as a `Decimal` first-class metric from day one**, printed as `$0` deliberately so it is never retrofitted.
- **The `__main__` double-import fix via `flightdeck/__main__.py`** — a genuinely subtle enum-identity bug fixed structurally rather than by convention.
- **The spec's "Deliberately cut" section with an acceptance guard on itself** ("must ship more new real cases than new schema fields, or the schema gets trimmed further"). That is unusually good self-discipline and should survive the migration.

---

## Addendum — contract v2 (2026-07-25, same day): what changes in this plan

The house contract absorbed Anthropic's demystifying-evals, harness-design, and
infrastructure-noise posts after this audit was written. The verdicts stand; amendments to the
migration plan:

1. **Reserve the tier seat with the other seats (Step 5).** Add `tier: regression | capability`
   to the case schema and a per-tier floor to `manifest.yaml` in the same schema bump. The
   existing manifest floors and both current suites are regression-tier machinery — name it. A
   capability tier (cases *supposed* to fail, trend-line only, never gating `_verdict`) is where
   Phase-2 agent ambitions get written down before they work; the two-band report grows a third
   line rather than a new mechanism.
2. **Step 6's retirement is correct as written** — it prunes on *duplication* grounds
   (architecture decision 19), which survives the v2 rule that universally-passing regression
   cases are guards. Do not extend it to pruning merely-always-green cases.
3. **Step 4's `refusal.yaml` must include `expect: granted` cases** — the schema already allows
   it; v2 makes matched negatives mandatory (a scope that *should* be granted, a benign
   near-miss to each denial) so the suite can register over-refusal as a regression.
4. **Reference solutions:** the recorded/authored provenance discipline already implies them for
   `coverage_definition`; extend the rule to every case kind — a case at 0% across runs is
   presumed broken, and its repair is its own reviewed diff.
5. **Trial isolation seat (amend Step 5's `runs` field):** when model calls land, trials must
   start from clean state, and infra errors get their own counted category in `RunRecord` —
   never scored as case failures. `env_fingerprint` already versions the environment; add
   resource caps/concurrency to it when a live tier appears.
6. **D8 v2:** when a spend-bearing tier exists, it is *scheduled* with a bounded budget and its
   absence is digest-visible. The `max_total_cost_usd: "0"` ceiling from Step 3 is the right
   forcing function — raising it is the visible act that creates the schedule obligation.
