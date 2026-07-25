# Phase 0 kill test report

Run by George on an open network, 2026-07-25. Output verbatim; interpretation
and the decisions it locks are in IDEATION.md §0.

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
