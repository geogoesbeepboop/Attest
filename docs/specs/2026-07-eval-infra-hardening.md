# Eval-infrastructure hardening (pre-Phase-1a)

*Living spec — updated in-diff as implementation teaches us things. Approved
2026-07-25. Predecessor: `docs/specs/2026-07-groundwork-architecture.md`
(binding architecture). Successor contract proposed at the foot of this file.*

## Contract

**Outcome:** The eval layer stops reporting numbers it cannot justify and starts
carrying run history — a `signal` split so no fabricated metric is ever printed, case
`provenance` with a ratchet toward real cases, a committed run history with a
before/after delta, per-case cost, and the first four eval cases derived from real
measured data (the Phase-0 coverage breakdown), with the sealed-holdout axis recorded
and enforced.

**Non-goals:** No data ingestion, no fact-store population, no live agents, no model
calls, no UI, no deploy. No Postgres writer for `eval_runs`. No new graders beyond the
one this contract needs.

**Acceptance evidence:** `./gate.sh` and `./evals.sh` green; Band 2 prints
`n=0 real … mean=n/a` instead of a fabricated `1.000`; Band 1 goes from 6 authored
cases to 6 authored + 4 non-authored, with `min_nonauthored_guarantee_cases`
ratcheting 0→4 in the same diff; `evals/history.jsonl` has a first record and
`delta.md` renders; a planted mechanics-suite test proves non-signal cases are
excluded from aggregation but still block on failure; the Parks reconciliation
discrepancy is recorded as an open item with a case pinning the derived value.

---

## Context

The repo is a merged walking skeleton (PR #2). The harness loop, ToolBroker, span
verifier, and two-band runner all work mechanically. What does not exist: any ingested
fact, any model call, any agent. The eval suite is 8 cases and its measured signal is
close to zero:

- **Band 2 reports a fabricated number.** `routing_replay.yaml` compares
  `recorded_route` to `expected_route`, both hand-authored in the same file. The
  grader compares a string to itself, and `evalrunner.py` prints `mean=1.000`. A
  fake headline metric living inside the eval layer is the exact failure the eval
  layer exists to catch.
- **Band 1 tests the parser, not the guarantee.** The six `span_binding` cases feed
  hand-authored strings to `verify_spans`. They are good cases, but they prove the
  verifier detects what we wrote — a unit test in eval clothing. The guarantee we
  sell is a property of the pipeline.
- **`eval_runs` is a table nobody writes to.** Consequence: "M=3 consecutive gates"
  in `AUTOMATION_BOUNDARY.md` is prose with no substrate, and the before/after case
  delta every evidence packet owes is transcribed by hand from stdout.

This contract lands before Phase 1a (ingest) deliberately: ingestion is the moment the
corpus is in hand and the cheapest time to draw a labeled golden set and seal a
holdout, and none of that is reproducible without the rails below.

### Two findings from planning that change the work

**1. The kill test's headline Parks number does not reconcile.**
`phase0/kill_test_report.md` Run 2 records per-category dollars and coverages.
Applying the script's own definition (`kill_test.py:166-174`, excluding
`CAPITAL CONTRACTS` + `TRUST & AGENCY`):

| Agency | Derived from recorded rows | Prose in report |
|---|---|---|
| NYPD (056) | **99.789%** | ~99.8% ✅ |
| Parks (846) | **99.132%** | ~98.9% ❌ |

NYPD matching exactly proves the method and isolates Parks. The $1.5M gap is far
outside display rounding — Parks payroll would need 99.22% coverage, not the recorded
99.5%. The Run-2 block is also a partial paste that omits the script's own
`EXPENSE-SIDE coverage` line, so `98.9%` came from something not in the repo.
**The verdict is unaffected** (both are far above the 60% threshold; the
capital-vs-expense hypothesis still stands). But the figure quoted in `HANDOFF.md`,
`IDEATION.md §0`, and the report is not derivable from committed data. This contract
pins the *derived* value and records the discrepancy as an open reconciliation item
for Phase 1a. It is the first real eval case catching a real defect on day one.

**2. The FY2026 holdout choice collides with already-published data.** The decided
axis is a held-out fiscal year (FY2026, which closed 2026-06-30, so it is complete).
But `phase0/kill_test_report.md` is committed in git and publishes exact FY2026
figures for agencies 846 and 056 — every coding session already has them in context.
Sealing cannot un-ring that bell. **Adjustment (within the decided axis, not a
reversal):**

- **Golden:** FY2024, FY2025, plus **FY2026 for agencies 846 and 056 only** (reason:
  published before the seal existed).
- **Sealed holdout:** FY2026, all other agencies (~100 remain).
- **Rotation:** when a fiscal year closes, the previous holdout year joins the golden
  set and the newly-closed year is sealed from a fresh snapshot. FY2027 seals on
  2027-06-30. Rejected: FY2027 as holdout now — an in-progress year is year-to-date
  only and invalid for close/variance semantics.

---

## Structure

```mermaid
graph TB
  subgraph now["Today"]
    R1[evalrunner.py<br/>untyped dicts, no history]
    C1[span_binding.yaml<br/>6 authored cases]
    C2[routing_replay.yaml<br/>tautological → fake mean 1.000]
    T1[(flightdeck.eval_runs<br/>no writer)]
    K1[phase0/kill_test.py<br/>overwrites the only record]
  end

  subgraph after["After this contract"]
    S[evalschema.py<br/>typed suites: signal / provenance / corpus]
    R2[evalrunner.py<br/>signal-aware aggregation, Grade+status+cost]
    H[evalhistory.py → evals/history.jsonl<br/>committed run history + delta.md]
    COV[core/coverage.py<br/>expense-side coverage definition]
    C3[coverage_definition.yaml<br/>4 recorded cases + fixture]
    M[manifest.yaml<br/>ratchets: nonauthored / sealed / unsnapshotted / holdout-year]
    K2[phase0/kill_test.py<br/>timestamped runs/, mode 'x']
    T2[(flightdeck.eval_runs<br/>marked Phase-1a, unchanged)]
  end

  R1 --> R2
  C1 --> C3
  C2 -->|retired to L0 test| R2
  K1 --> K2
  T1 -.no writer exists.-> T2
  S --> R2
  R2 --> H
  R2 --> M
  COV --> C3
  C3 --> R2
  K2 -->|Run-2 addendum| C3
  COV -.consumed by Phase 1a SQL + audit page.-> after
```

---

## Steps

### 0. Protect the kill-test report — do first, step 6 reads it
`phase0/kill_test.py:266` writes `"phase0/kill_test_report.md"` with mode `"w"`, on a
CWD-relative path. That file is the only surviving record of the measured numbers (no
data is cached; the script refetches live). A re-run destroys the hand-curated Run-1
and Run-2 commentary.

- Default out → `Path(__file__).parent / "runs" / f"kill_test_{…UTC…}.md"`, mode `"x"`
  so a collision raises rather than overwrites; `--out` override.
- Module docstring + a header banner on `kill_test_report.md`: curated, hand-appended,
  never a write target.
- Do **not** gitignore `phase0/runs/` — raw runs are evidence and the FY-comparison
  input for Phase 1a.

### 1. Typed suite schema — `apps/api/src/attest/flightdeck/evalschema.py` (new)
Pydantic v2 (already a dependency), `extra="forbid"`, discriminated union on `kind`.
Today a misspelled `provenance:` is silently ignored and a misspelled
`expect_verdicts` surfaces as an uncaught `KeyError` traceback.

- `Signal = real | mechanics`. **Definition (mechanically checkable, goes in the
  spec):** a suite is `real` iff its grader's verdict depends on code or data outside
  the case file. `grade_span_verify` calls `core.spans.verify_spans` → real.
  `grade_recorded_route` compares two constants in the same file → mechanics.
- `Provenance = authored | recorded | sampled`. Not synonyms: `authored` carries no
  distributional claim; `recorded` is a bug museum, selection-biased toward known
  failures; `sampled` is drawn by a defined procedure from a defined snapshot and is
  the **only** kind supporting a statistical claim.
- `CorpusRef { snapshot_id, fiscal_years, agencies, scope: golden|holdout }`;
  `snapshot_id` accepts the sentinel `"unsnapshotted:<reason>"` pre-Phase-1a.
- `SuiteDoc { suite, band, signal, dataset_version, provenance, corpus?, cases }`;
  `BaseCase { id, kind, provenance?, source? }`.
- Runner-enforced loud problems: `signal: real` requires `corpus`; a plain suite may
  not declare `scope: holdout` and a sealed suite may not declare `scope: golden`; a
  sealed suite may not reference an external fixture path (the seal must not leak by
  reference); `provenance != authored` requires `source`.
- Spec clarification: **`dataset_version` versions the case file; `snapshot_id`
  versions the data.** Today they are conflated.

### 2. Kill the fabricated headline — `evalrunner.py`
- `CaseResult` gains `signal`, `provenance` (denormalized from the suite; both survive
  `redacted()` — neither leaks holdout content).
- Aggregation counts **real cases only**; `guarantee_pct()` returns `None` when there
  are zero real guarantee cases (today it returns a vacuous `100.0`). Bands report
  `real_total / real_passed / pct(nullable) / mechanics_total`.
- **Gating is unaffected by `signal`** — every case, mechanics included, still blocks
  Band 1 on failure. A mechanics fixture failing means the runner is broken; that must
  block. `signal` governs aggregation only.
- **Retire `routing_replay.yaml`** from `evals/cases/`. Its only job is proving Band-2
  aggregation prints, and `tests/test_evalrunner.py` already does that in `tmp_path`.
  Mechanics belong in L0 tests, not the eval corpus. Keep `grade_recorded_route` — it
  is the Phase-4 shape and stays exercised by that test. Band 2 then honestly reads
  `n=0 real … mean=n/a`. Nothing in CI asserts a non-empty Band 2.
- New planted test: a `signal: mechanics` judgment suite scoring 1.0 must leave
  `mean_score` null; a `signal: mechanics` guarantee suite failing must still exit 1.

### 3. Provenance ratchet + two silent-green holes — `manifest.yaml`, `evalrunner.py`
```yaml
expected_suites:
  span_binding:        {band: guarantee, signal: real}
  coverage_definition: {band: guarantee, signal: real}
min_guarantee_cases: 10
min_nonauthored_guarantee_cases: 4    # THE RATCHET — 0 before step 6, 4 after
min_sealed_guarantee_cases: 1         # checked only when sealed_included
max_unsnapshotted_suites: 2           # ratchets to 0 in Phase 1a
holdout_fiscal_years: ["2026"]
holdout_year_exceptions: [{fy: "2026", agencies: ["846", "056"], why: "published in phase0/kill_test_report.md before the seal existed"}]
```
- **Weak-ratchet fix** (`min_guarantee_cases: 5` with 6 present): keep `>=` at runtime
  for a truncated load, and add `tests/test_manifest_is_exact.py` asserting
  `min_guarantee_cases == actual real guarantee count` against the real manifest and
  real cases dir. Adding or retiring a case then forces a manifest line in the same
  diff — which the manifest header already demands, now enforced. Rejected a full
  `case_ids:` roster as over-engineering; the equality test buys most of it in six
  lines.
- Enforce the holdout axis from the manifest (no separate policy file): no
  `scope: golden` suite may declare a fiscal year in `holdout_fiscal_years` unless
  matched by an exception. Straying a golden case into the holdout year is the one
  leak an honest agent commits by accident.
- **Silent-green hole A:** CI asserts `sealed_included` but never that the sealed band
  contains cases — an empty decrypt passes today. Closed by
  `min_sealed_guarantee_cases`.
- **Silent-green hole B:** `evalrunner.py:193` collapses "no key" (benign, expected
  locally) with "holdouts dir not found" (a path bug — the default `../../holdouts` is
  relative to `apps/api` and misses silently if invoked from the repo root). Both
  print the reassuring "expected outside CI". Split them: a missing holdouts
  **directory** is a loud problem; only a missing **key** is benign. Sweep
  `evalrunner.py` / `seal.py` / `evals.sh` for the same relative-path class (it is the
  same bug as step 0).

### 4. Grade result type: status + cost — `evalrunner.py`
- `Status = pass | fail | error`; graders return
  `Grade { status, score, detail, cost_usd: Decimal }` and receive a `GradeContext`
  (carries `cases_dir` so step 6's grader can resolve its fixture).
- `CaseResult` gains `status` and `cost_usd`. `passed` stays a `bool` for gate logic
  (`error` is not-passed), but `status` distinguishes "the grader blew up" from "the
  answer was wrong" — `eval_runs.passed` already promises `pass|fail|error` and today
  can never emit `error`.
- Report adds `cost: {total_usd, per_accepted_case_usd}` per band and prints it.
  Printing `$0.0000` today is honest and puts the CLAUDE.md headline KPI on screen
  from day one, so it is never retrofitted.
- Implementation note: `json.dumps` cannot serialize `Decimal` — add an encoder
  default that emits a decimal string, not a float.

### 5. Run history + delta — `evalhistory.py` (new), `evals/history.jsonl` (committed)
**Design decision: a git-committed JSONL is the source of truth; Postgres is not
written this contract.** The deciding fact is that the CI evals job has no Postgres
service and GitHub Actions has no persistent database — `--record` to a DB would need
hosted infra and credentials that do not exist. JSONL is durable, ordered, diffable,
reviewable, needs zero infrastructure, works offline, and puts eval history in the
same audit trail as the code that produced it, which is on-thesis.

- **Read is always on; write is explicit.** Every run — local, CI, no flag — loads the
  last record and prints the delta. Missing file → `no baseline (first recorded run)`,
  loud, non-blocking. `./evals.sh --record` appends one line. **CI does not record**;
  recording is an act of a session closing a contract, committed with the evidence
  packet. That avoids per-push churn and conflicts on an append-only file.
- One line per run (not per case), so diffs stay to a single appended line: gate id,
  `git_sha` + dirty flag, scorer/env versions, dataset versions, snapshot ids, bands,
  cost, and a per-case `{status, score}` map. Sealed cases appear under their
  **hashed** id (`redacted()` already produces it), so committing history leaks
  nothing.
- `Delta { regressed, fixed, added, retired, still_failing, pct before/after,
  cost before/after }` → printed and written to `evals/delta.md` (gitignored beside
  `report.json`) as a paste-ready evidence-packet block. Retirement gets no separate
  blocker — step 3's exact-floor test already blocks silent removal, and two
  mechanisms for one failure is worse than one.
- **Write into `AUTOMATION_BOUNDARY.md`: a "gate" for M=3 is a recorded run in
  `evals/history.jsonl`.** Today M=3 is ambiguous (three CI runs of one commit? three
  merges?) and therefore unimplementable. Under this design it means three consecutive
  contract closes — stricter and meaningful. Also: promotion precision must be
  measured over `provenance: sampled` holdout cases only.

### 6. The first real eval cases — `core/coverage.py` (new) + fixture + suite
**Where the computation lives: `apps/api/src/attest/core/coverage.py`.** Product code
calls it — the locked decision is that capital spend is surfaced on the audit page
("$597.8M capital — tracked against the capital plan"), a product view, so the API
must not import `flightdeck` to render it. `core` owns it; the grader imports it. No
import-lint interaction (pure, no side-effectful imports). Money is `Decimal`, not the
kill test's `float`.

- `EXPENSE_EXCLUDED_CATEGORIES = {"CAPITAL CONTRACTS", "TRUST & AGENCY"}` as a named
  constant, not a literal buried in a function.
- `CategoryCoverage` / `CoverageBreakdown` with `from_categories(...)` (what the eval
  case pins) and `from_rows(...)` (what Phase 1a SQL will feed), exposing
  `expense_side_coverage`, `excluded_dollars`, `total_dollars`.
- Load-bearing choice: `expense_side_coverage` must be derivable **from the
  per-category breakdown alone**. The fixture records per-category rows; the case
  asserts the definition reproduces the headline from them; Phase 1a's SQL produces
  the same `CategoryCoverage` rows from the fact store and feeds the *same* function.
  The two are comparable by construction — which answers the real risk that a Phase-1
  rewrite normalizes differently and silently stops being comparable to the kill test.
  Explicitly **not** tested here: that Phase 1a re-derives the same per-category
  dollars from raw data. That is a separate `recorded` case against a snapshot,
  Phase 1a's job.
- Fixture `evals/fixtures/kill_test_fy2026_coverage.yaml` — verbatim Run-2 rows for
  both agencies, header stating: source `phase0/kill_test_report.md` Run 2,
  2026-07-25, live fetch, **not reproducible from the repo** (no data cached, source
  APIs mutable); this file *is* the record. `snapshot_id:
  "unsnapshotted:phase0-killtest-2026-07-25"`.
- New grader kind `coverage_definition`; new suite `evals/cases/coverage_definition.yaml`
  (`band: guarantee`, `signal: real`, `provenance: recorded`, corpus FY2026 /
  agencies 846+056 / `scope: golden`). Four cases:
  1. `cov-nypd-fy2026-expense-side` → **99.79% ±0.1pp**. First, because it reconciles
     exactly and is the proof the definition is right.
  2. `cov-parks-fy2026-expense-side` → the **derived 99.13% ±0.1pp**, with an inline
     comment recording that the prose says ~98.9% and the recorded rows do not produce
     it. **Do not pin 98.9%.**
  3. `cov-parks-fy2026-excluded-dollars` → `597,764,304` (capital $597,754,529 + trust
     $9,775). Pins the audit-page disclosure figure as part of the definition.
  4. `cov-others-over-100-not-clamped` → Parks `OTHERS` at 100.8% must survive.
     Coverage is dollar-weighted with negative amounts (refunds) in unlinked rows, so
     it is genuinely unbounded above. Without this, a Phase-1a SQL author "fixes" it
     with `LEAST(1.0, …)` and silently changes the definition.
  - Tolerances: fixture coverages carry 0.1pp display precision, so aggregates carry
    ~±0.03pp propagated error; ±0.1pp is comfortable and non-flaky. Assert derived vs
    reported category totals with **$2 slack** (Parks' rows sum to $1,247,876,295 vs
    the reported $1,247,876,294; NYPD is exact) — pins exhaustiveness without going
    flaky on rounding.
- **Append** a Run-2 addendum to `phase0/kill_test_report.md` recording the
  98.9-vs-99.13 discrepancy as an open reconciliation item for Phase 1a (append is
  safe after step 0). Repo doctrine — bugs become eval cases before fixes; this one
  becomes case #2.

### 7. Docs — the decisions, recorded where sessions read them
- `docs/specs/2026-07-groundwork-architecture.md` — new section "Eval corpus scope &
  holdout doctrine (2026-07-25)" + decision rows appended to the ledger: the
  `signal` definition, the three provenance semantics, JSONL-as-history, the holdout
  axis + 846/056 exception + rotation policy, the `dataset_version` vs `snapshot_id`
  split, and the Band-1 case-authoring doctrine (**once agents land, Band-1 cases are
  recorded pipeline outputs, not hand-authored strings; hand-authored strings are L0
  unit tests**).
- `snapshot_id` format defined now, built in Phase 1a:
  `{corpus}-fy{years}-{iso8601Z}-{sha256[:12]}` over a canonical manifest (per source:
  dataset id, `publication_date`, row count, sha256 of raw bytes), stored at
  `evals/snapshots/<snapshot_id>.json` — **manifest only, never the data**. This is
  what makes `dataset_version` mean anything: the budget dataset publishes ~3×/year
  and Checkbook is live, so a version string that does not pin bytes is decoration.
- `holdouts/README.md` — the axis, the exception and why, rotation, and what a session
  may infer from it (nothing).
- `AUTOMATION_BOUNDARY.md` — gate := recorded run; precision measured over `sampled`.
- `IDEATION.md §0` — dated decision lines (repo convention).
- `docs/agents/README.md` fleet invariants — one place; cards state deviations only.
- `CLAUDE.md` — document `./evals.sh --record`.
- `gate.sh` — add `alembic check`. `tables.py` is the declared source of truth and
  `0001` `create_all`s it wholesale, so drift between them is currently undetected.
  One line, cheap, and adjacent.

---

## Deliberately cut

Planning surfaced a real risk worth naming: this contract adds ~8 schema fields and
four manifest floors against four new real cases. That is the failure mode this
contract exists to prevent, reproduced one level up. Cuts, and why:

- **Postgres `eval_runs` writer and migration `0002`.** No persistent DB exists in CI,
  so nothing would read it. Adding columns to a table with no writer is speculative
  schema. Instead: a comment on `flightdeck/tables.py` marking `eval_runs` as awaiting
  Phase 1a's deployed environment, and a spec note that JSONL is the interim history.
  (The gap it would have fixed is real and recorded: the table has **no run-identity
  column**, so "M=3 consecutive gates" is unqueryable from it — resolved instead by
  `gate_run_id` in the JSONL.)
- **`latency_ms`.** Deterministic-grader latency is noise; it would never be compared
  and never gated. Reintroduce when model-backed graders land.
- **A separate `corpus_policy.yaml`.** Folded into `manifest.yaml` — one fewer file
  for the same enforcement.
- **A `case_ids:` roster in the manifest.** The exact-count equality test covers it.

**Acceptance guard on the contract itself:** it must ship more new real cases than new
schema fields, or the schema gets trimmed further. First cut if it does not: the
manifest holdout-year enforcement (keep the prose).

---

## As-built adjustments (from implementation + adversarial critic review)

The critic pass found two blocking defects and several bypasses. Each is now
code + a planted test; recorded here so this file stays the reference.

- **`--record` appended before the gate decided.** A manifest problem (vanished
  suite, empty sealed band, golden case in the holdout year) leaves
  `bands.guarantee.pct` at 100.0, so a red run was appended to history looking
  exactly like a green one — and a recorded run is what M=3 promotion counts.
  The verdict is now computed first; a failing run is refused, loudly.
- **`signal` was self-declared, so it could be inflated.** Demoting a suite to
  `mechanics` could not hide a regression (gating ignores signal), but nothing
  stopped a future suite declaring `real` over a tautological grader and
  restoring the fabricated climbing mean. Signal is now derived from the grader
  (`GRADER_SIGNAL`); a suite declaration that disagrees blocks.
- **The ratchets were mirrors.** `test_manifest_is_exact` asserts the floors
  *equal* today's counts, and equality is symmetric: delete four cases, edit two
  manifest lines, stay green. Floors are now also compared against the last
  recorded run (`evalhistory.ratchet_problems`), which is the only thing that
  remembers what the suite used to be worth. Retirement stays legitimate but
  requires editing history — a visible act.
- **Holdout-year enforcement had two clean bypasses.** `corpus` was optional for
  authored suites, and an agent hand-writing a case from sealed-year figures
  correctly labels it `authored` — the unchecked path, and precisely the leak
  the check claimed to catch. Also, an omitted `fiscal_years` skipped the check
  while looking scoped. Now: exactly one of `corpus` / `no_corpus_reason` is
  required, and `fiscal_years` must be non-empty.
- **`snapshot_id` was a prefix test**, so `max_unsnapshotted_suites: 0` — the
  first acceptance line of the Phase-1a contract — was satisfiable by inventing
  a string without the sentinel. Now format-validated against decision 21.
- **`reported_total_dollars` was dead data.** The `$2 slack` exhaustiveness
  check this spec promised was implemented as an assertion against a constant
  transcribed from the rows themselves — which passes even if a category is
  dropped and the constant updated in the same edit. It now compares against the
  report's independently-printed agency total.
- **History reads were brittle and leaked a hill-climbing signal.** `from_json`
  was `cls(**json.loads(line))`, so adding any field would hard-crash
  `./evals.sh` for everyone (and the obvious fix — deleting the file — destroys
  the M=3 count). Now schema-versioned and tolerant. Separately, a committed
  per-case pass/fail *trajectory* for sealed cases is holdout feedback: diff two
  runs, see which hashed ids flipped, hill-climb. Sealed rows are now dropped
  from history entirely; aggregate counts remain.
- **The `python -m` double-import was fixed by convention, not structure.**
  Added `flightdeck/__main__.py` so the runner is never `__main__`; `evals.sh`
  invokes `python -m attest.flightdeck`.
- **`seal.py` had the same CWD-relative path bug** the runner did, with no
  existence check. Anchored to the file and checked.

Corrections to this spec's own text: `max_unsnapshotted_suites` shipped as `1`,
not the `2` written above; the `flightdeck/tables.py` comment and the `seal.py`
path sweep, both promised and initially skipped, are now delivered.

## Known gap — carried, not closed

**The sealed holdout must be re-sealed and only George can do it.**
`holdouts/span_binding.holdout.age` was sealed under the pre-`signal` schema
(`{suite, band, dataset_version, cases}`). With `signal`/`provenance` now
required under `extra="forbid"`, it fails validation. The decrypt key IS a repo
secret (set 2026-07-25T07:12), so **CI will decrypt it and go red** — while
local runs stay green, because the sealed band only ever executes in CI.

This is deliberately not papered over: adding schema defaults so a legacy sealed
file quietly parses under assumed values would make it not a holdout. Coding
sessions cannot fix it either, since doing so means reading the plaintext, which
CLAUDE.md forbids. What this diff does instead is make the failure impossible to
ship silently again — `tests/test_sealed_path.py` exercises the full sealed path
against an ephemeral identity, including a legacy-schema case that must fail
loudly.

### The fix — for George only, copy-paste

The whole repair is **three lines added to one YAML file, then re-sealed.** No
schema change, no code change.

**1. Decrypt to a scratch dir outside the repo.** There is no `age` binary on
the dev host and no decrypt CLI in this repo, deliberately — a decrypt command
sitting in `apps/api/` is one an agent can run. Use pyrage directly, from
`apps/api/`:

```bash
mkdir -p ~/attest-holdout-tmp && uv run python -c "
from pyrage import decrypt, x25519
from pathlib import Path
key = Path.home().joinpath('.config/attest/holdout.key').read_text().strip()
data = decrypt(Path('../../holdouts/span_binding.holdout.age').read_bytes(),
               [x25519.Identity.from_str(key)])
Path.home().joinpath('attest-holdout-tmp/span_binding.yaml').write_bytes(data)
print('decrypted to ~/attest-holdout-tmp/span_binding.yaml')"
```

**2. Add three lines** to `~/attest-holdout-tmp/span_binding.yaml`, next to the
existing `suite:` / `band:` / `dataset_version:` keys:

```yaml
signal: real
provenance: authored
no_corpus_reason: tests the span verifier on constructed strings; no dataset to pin
```

`provenance: authored` is the honest value — `holdouts/README.md` records that
this suite was hand-written in the same session that built the sealing
mechanism. **Do not write `sampled`:** that asserts a defined draw from a corpus
snapshot, which is exactly what `AUTOMATION_BOUNDARY.md` now measures promotion
precision over, and no such draw exists until Phase 1a. It would also force a
`corpus` block with no truthful values to put in it.

**3. Re-seal over the existing file**, from `apps/api/`:

```bash
uv run python -m attest.flightdeck.seal ~/attest-holdout-tmp/span_binding.yaml ../../holdouts/span_binding.holdout.age
```

**4. Verify locally with the key — do not wait for CI**, from the repo root:

```bash
ATTEST_HOLDOUT_KEY="$(cat ~/.config/attest/holdout.key)" ./evals.sh
```

Expect `sealed_included` true and the sealed cases counted in Band 1, with no
`holdout sealed — skipped` line. That is the same code path CI runs, so a green
result here means a green result there.

**5. Delete the plaintext:** `rm -rf ~/attest-holdout-tmp`, then commit the
re-sealed `.age` file.

## Verification

1. `docker compose -f infra/docker-compose.yml up -d db && ./gate.sh` — green,
   including the new `alembic check` and `test_manifest_is_exact.py`.
2. `./evals.sh` — Band 1 reads `10/10 = 100.0%` over **real** cases; Band 2 reads
   `n=0 real … mean=n/a`; cost line prints; delta prints
   `no baseline (first recorded run)`; `holdout sealed — skipped` still appears.
3. `./evals.sh --record` then `./evals.sh` — second run prints a delta with
   `added: 0, regressed: 0` against the committed baseline; `history.jsonl` has one
   line; `delta.md` renders.
4. **Planted failures** (the repo's own doctrine — a verifier that never caught
   anything is not a verifier), each run once and kept as a test:
   - a mechanics judgment suite scoring 1.0 leaves `mean_score` null;
   - a mechanics guarantee suite failing still exits 1;
   - deleting a case without editing the manifest fails `test_manifest_is_exact`;
   - pointing `--holdouts` at a nonexistent dir is now a loud problem, not
     "expected outside CI";
   - a `provenance: recorded` case with no `source` is rejected;
   - a golden suite declaring FY2026 for an agency outside the exception list is
     rejected.
5. Flip `cov-parks-fy2026-expense-side` to the prose's 98.9% → the case must fail.
   That is the evidence the discrepancy is real and the case is load-bearing.
6. **Adversarial review before the packet:** fresh-context critic reads only the diff
   and this spec (never the session), prompted to refute — specifically, whether the
   `signal` split can be gamed to hide a real regression, and whether the coverage
   fixture actually constrains a Phase-1a rewrite or merely restates itself.
7. **Delta for the packet:** Band 1 real cases 6 → 10; non-authored guarantee cases
   0 → 4; Band 2 reported cases 2 → 0 (both retired as non-signal); suites 2 → 2.

---

## Proposed next contract (Phase 1a — ingest)

**Outcome:** FY2024–26 checkbook + budget + actuals for the full corpus ingested
through versioned data contracts into the fact store, behind a content-hashed corpus
snapshot; contract violations quarantine rather than corrupt facts; rollup facts
reconcile against published Expense Actuals; the golden set is drawn and the FY2026
holdout sealed.

**Non-goals:** No UI, no deploy, no agents (those are Phase 1b and Phase 2).

**Acceptance:** the snapshot manifest pins bytes and `max_unsnapshotted_suites`
ratchets to 0; quarantine surfaces amber on contract violation; the Parks
98.9-vs-99.13 discrepancy is resolved from real data; `coverage_definition` cases pass
against fact-store-derived `CategoryCoverage` rows, not just the fixture.

Known hazards to carry in (found during planning): `kill_test.py`'s `MAX_PAGES=25`
silently truncates above 500k rows per agency with no signal; `fetch_budget_rows`
takes `max(publication_date)` jointly across all agencies, which can filter an agency
to zero rows in a multi-agency pull; and the budget dataset publishes ~3×/year, so
snapshot selection is a contract decision, not an implementation detail. Each becomes
an eval case before its fix.
