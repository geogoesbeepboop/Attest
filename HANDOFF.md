# Handoff — Attest (as of 2026-07-25, eval-infra round closed)

Resume from this file + `CLAUDE.md` (auto-read). The repo is a build monorepo;
earlier state below the line still applies as history.

## BLOCKING — needs George, cannot be done by a coding session

**The sealed holdout must be re-sealed.** `holdouts/span_binding.holdout.age`
was sealed under the pre-`signal` schema (`{suite, band, dataset_version,
cases}`). This round made `signal` and `provenance` required under
`extra="forbid"`, so it now fails validation. The decrypt key **is** a repo
secret (set 2026-07-25T07:12), which means **CI will decrypt it and go red**
while local `./evals.sh` stays green — the sealed band only ever runs in CI.

A session cannot fix this: re-sealing requires reading the plaintext, which
CLAUDE.md forbids. It was also deliberately not papered over with schema
defaults — a holdout that quietly parses under assumed values is not a holdout.

**The fix is three lines added to one YAML file, re-sealed.** Full copy-paste
commands are in `docs/specs/2026-07-eval-infra-hardening.md` under "Known gap".
In short: decrypt to `~/attest-holdout-tmp/` (outside the repo), add

```yaml
signal: real
provenance: authored
no_corpus_reason: tests the span verifier on constructed strings; no dataset to pin
```

re-seal over `holdouts/span_binding.holdout.age`, delete the plaintext, then
verify locally with the key in the environment — do not wait for CI:

```
ATTEST_HOLDOUT_KEY="$(cat ~/.config/attest/holdout.key)" ./evals.sh
```

`provenance: authored` is the honest value: `holdouts/README.md` records that
this suite was hand-written in the session that built the sealing mechanism. Do
not write `sampled` — that claims a defined draw from a corpus snapshot, which
is what `AUTOMATION_BOUNDARY.md` measures promotion precision over, and none
exists yet. `sampled` would also force a `corpus` block with no honest values.

`tests/test_sealed_path.py` now drives the full sealed path against an ephemeral
identity, so this class of break cannot ship silently again.

## Where things stand

- **Eval-infra round: CLOSED (2026-07-25).** Spec:
  `docs/specs/2026-07-eval-infra-hardening.md`. The eval layer stopped reporting
  numbers it could not justify:
  - `signal` (real/mechanics) — only suites whose grader depends on code or data
    outside the case file aggregate into a reported score. Band 2 now honestly
    reads `n=0 real, mean=n/a` instead of a fabricated `1.000`. Signal governs
    aggregation only; mechanics failures still block.
  - `provenance` (authored/recorded/sampled) with a non-authored floor that
    ratchets up, measured against committed history rather than against itself.
  - Run history in `apps/api/evals/history.jsonl` + a packet delta. Defines one
    "gate" for M=3 promotion as one recorded run. A red run is never recorded.
  - Band 1 went from 6 authored cases to 6 authored + 4 recorded, the latter
    built on measured Phase-0 data via `attest.core.coverage`.
  - Holdout axis locked: held-out fiscal year, FY2026 sealed except agencies
    846/056, rotation on each year close — enforced by the runner.
- **Gates green:** `./gate.sh` (now incl. `alembic check`), `./evals.sh`
  Band 1 10/10 = 100%, Band 2 n/a. 75 tests (was 24).
- **Two rounds of adversarial review** ran; all findings either fixed or
  recorded as the carried gap above.

## Open item (tracked, not blocking)

**The Phase-0 Parks figure does not reconcile.** `phase0/kill_test_report.md`
prose says ~98.9% expense-side coverage for Parks; the per-category rows the
report itself prints derive **99.13%**. NYPD reconciles exactly (99.79%), which
isolates Parks rather than the method. The kill-test verdict is unaffected —
both are far above the 60% threshold and the capital-vs-expense hypothesis
stands — but the figure is not derivable from anything committed, and the source
data cannot be refetched identically (live, mutable APIs). Eval case
`cov-parks-fy2026-expense-side` pins the derived value. Prefer "≥99%
expense-side, Parks" in external prose until Phase 1a resolves it from real data.

## Next steps (in order)

1. Re-seal the holdout (above), confirm CI green, merge.
2. **Phase 1a (proposed contract, foot of the eval-infra spec):** ingest
   FY2024–26 checkbook + budget + actuals through versioned data contracts into
   the fact store behind a content-hashed corpus snapshot; contract violations
   quarantine; rollups reconcile against published Expense Actuals; draw the
   golden set and seal the FY2026 holdout.
   Hazards found during planning, each to become an eval case before its fix:
   `kill_test.py`'s `MAX_PAGES=25` silently truncates above 500k rows/agency;
   `fetch_budget_rows` takes `max(publication_date)` jointly across agencies and
   can filter one to zero rows; the budget dataset republishes ~3×/year, so
   snapshot selection is a contract decision. Also: `normalize_category` raises
   on null and treats blank as expense-side — Phase 1a must decide that
   deliberately (`test_normalize_rejects_missing_category_loudly` documents it).
3. Then Phase 1b: Ledger (virtualized grid) + Flux View + deploy.

## Pointers

- Eval-infra spec: `docs/specs/2026-07-eval-infra-hardening.md`
- Binding architecture: `docs/specs/2026-07-groundwork-architecture.md`
- Anatomy cards: `docs/agents/` (README = fleet invariants)
- Automation floor: `AUTOMATION_BOUNDARY.md`
- Kill test (closed, with 2026-07-25 addendum): `phase0/`
- Design/decision board:
  https://claude.ai/code/artifact/779b2568-07d3-4521-8cea-3badc5cca14f

---

## Prior state (groundwork round, 2026-07-24)

- Groundwork round closed: 16 dated decisions, modular monolith (FastAPI +
  Next, OpenAPI→TS drift gate), thin custom agent loops, ToolBroker chokepoint
  with signed receipts, Postgres-only, promotion at N=200/≥98%/M=3, 0.5% error
  budget with fail-closed demotion, two-band eval runner with age-sealed
  holdouts, doctrines: no persistent agent memory, hostile-data posture.
  PR #2 merged. Anatomy cards for all 7 agents in `docs/agents/`.

## Prior state (ideation era, for history)

- Attest Stack decision over 6 ideation rounds; kill test PASSED and CLOSED
  (expense-side linkage — see the open item above on the Parks figure; Parks gap
  was $597.8M capital contracts by design). Classification cut by the Oklahoma
  rule. Value thesis, two-band reporting, automation boundary locked. PR #1
  merged.
