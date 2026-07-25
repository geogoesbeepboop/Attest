# Phase 0 kill test report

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
