# Phase 0 kill test report

> **CURATED — hand-appended, never a script write target** (locked 2026-07-25).
> `kill_test.py` writes timestamped runs to `phase0/runs/` and refuses `--out`
> pointed here. This file is the *only* surviving record of the measured
> numbers: no source data is cached in the repo and both APIs are live and
> mutable, so an overwrite is unrecoverable. Append; never replace.

Two runs by George on an open network, 2026-07-25. Output verbatim;
interpretation and the decisions locked are in IDEATION.md §0.

## Run 2 — per-spending-category breakdown (hypothesis CONFIRMED, Phase-0 linkage CLOSED)

Parks' whole-agency 51.7% is fully explained by capital spending, which maps to
the capital plan by design, not the expense budget:

```
## Agency 846 (Parks)
Coverage by spending category:
  - CAPITAL CONTRACTS: 0.0% of $597,754,529
  - PAYROLL:          99.5% of $545,879,718
  - CONTRACTS:        97.2% of $104,024,442
  - OTHERS:          100.8% of $207,831
  - TRUST & AGENCY:    0.0% of $9,775

## Agency 056 (NYPD)
Coverage by spending category:
  - PAYROLL:         100.0% of $6,256,236,124
  - CONTRACTS:        97.9% of $698,636,437
  - CAPITAL CONTRACTS: 0.5% of $168,974,595
  - OTHERS:          100.1% of $7,705,744
```

Expense-side coverage (payroll + contracts + others): **~98.9% (Parks)** and
**~99.8% (NYPD)** — both far above the 60% threshold. Decisions locked:

- Expense flux scopes to expense-side spending categories; the kill-test verdict
  now computes on that grain (script updated).
- Capital spend is routed out of expense flux and surfaced explicitly on the
  audit page ("$597.8M capital — tracked against the capital plan, not the
  expense budget"), never silently dropped. A capital module is future scope.
- The occasional >100% figure is a dollar-weighted artifact of negative amounts
  (refunds/adjustments) in unlinked rows; noted for the audit page, immaterial
  to the verdict.

### Addendum 2026-07-25 — the Parks expense-side figure does not reconcile (OPEN)

Appended during the eval-infrastructure round, while turning this breakdown into
the first real eval cases. Applying the script's own definition (`kill_test.py`
`linkage`, excluding CAPITAL CONTRACTS + TRUST & AGENCY) to the Run-2 rows above:

| Agency | Derived from the recorded rows | Prose above |
|---|---|---|
| NYPD (056) | **99.789%** | ~99.8% — reconciles exactly |
| Parks (846) | **99.132%** | ~98.9% — **does not reconcile** |

NYPD matching to three digits proves the method, which isolates Parks as the
anomaly. The ~$1.5M gap is far outside display rounding: Parks payroll would
need 99.22% coverage to yield 98.9%, not the 99.5% recorded above. Note also
that the Run-2 block is a partial paste — it omits the script's own
`EXPENSE-SIDE coverage` line — so `~98.9%` came from output not preserved in
this repo, and cannot be re-derived (the script refetches live and the sources
are mutable).

**The verdict is unaffected.** Both agencies sit far above the 60% threshold and
the capital-vs-expense hypothesis still holds on either figure; nothing decided
in IDEATION §0 changes.

**Status: open, carried into Phase 1a.** Eval case `cov-parks-fy2026-expense-side`
pins the *derived* 99.13%, never the hand-typed 98.9%, so the definition stays
falsifiable. Resolution comes from real ingested data in Phase 1a. Until then,
prefer "≥99% expense-side, Parks" over the specific figure in external prose.

## Run 1 — original output

```
Fiscal year 2026; agencies 846, 056.

Budget rows fetched (latest publication): 5085

## Agency 846
Fields returned by Spending API: ['agency', 'budget_code', 'check_amount',
'department', 'document_id', 'expense_category', 'fiscal_year', 'issue_date',
'payee_name', 'spending_category']
Spend rows: 49843; budget lines: 1981; total $1,247,876,294
Coverage at agency x budget_code: 51.7%
Coverage at agency x expense-category name: 8.1%
Oklahoma baseline: payee->category lookup accuracy 94.8% on 9960 holdout rows
(100% payees seen)
-> CLASSIFICATION FEATURE PRESUMED CIRCULAR: CUT (pre-committed rule)

## Agency 056
Fields returned by Spending API: ['agency', 'budget_code', 'check_amount',
'department', 'document_id', 'expense_category', 'fiscal_year', 'issue_date',
'payee_name', 'spending_category']
Spend rows: 92032; budget lines: 3104; total $7,131,552,900
Coverage at agency x budget_code: 97.4%
Coverage at agency x expense-category name: 7.8%
Oklahoma baseline: payee->category lookup accuracy 87.7% on 17967 holdout rows
(98% payees seen)

## Verdict
- Agency 846: FAIL (best-grain coverage 51.7%; threshold 60%)
- Agency 056: PASS (best-grain coverage 97.4%; threshold 60%)
```
