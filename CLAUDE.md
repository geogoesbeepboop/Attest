# Attest — repo guide for Claude sessions

Attest is an auditability-first agentic close & variance platform: a fleet of
agents runs month-end close and plan-vs-actuals on New York City's real public
ledger (flagship tenant), wrapped in three layers — Warrant (deny-by-default
permissions, mandates, dual-auth, signed receipts), Flightdeck (golden datasets,
CI eval gates, drift, COGS ledger, postmortems), Clearing (x402-metered usage,
double-entry billing, refusal-as-unbilled).

## Read in this order

1. `HANDOFF.md` — current state, decisions ledger, next steps.
2. `IDEATION.md` — full spec; §0 is the living status/decisions section.
3. `AUTOMATION_BOUNDARY.md` — the floor on what may be automated (three tiers +
   promotion mechanism). Binding on Warrant policy design and the eval layer.
4. `phase0/` — kill-test script and results (passed & closed 2026-07-25).

## Status

Phase 0 data questions are CLOSED (expense-side linkage ~99%, flux grain locked
at agency × budget_code on expense-side spending categories, classification
feature cut by the pre-committed Oklahoma rule). Next: the eval-layer +
architecture planning round, then Phase 1 (fact store + Ledger + Flux, no
agents).

## Standing conventions

- Decisions are recorded in IDEATION.md §0 with dates; kill criteria are
  pre-committed before tests run, and the numbers decide.
- Evals-first: no agent ships without golden datasets and a sealed holdout.
- Two-band eval reporting: saturating guarantees (span-binding, pinned at 100%
  by the verifier) are reported separately from climbing judgment metrics.
  Headline KPIs: escalation rate at fixed error budget, cost per accepted case,
  value surfaced per period (Findings Ledger).
- Agents cite, never compute. Every numeric span binds to a fact or is rejected.
- Value thesis: outputs terminate in decisions with dollars attached, not
  reports. Correct numbers are the floor; moved dollars are the goal.

## Reference

Design/decision board (all rounds in version history):
https://claude.ai/code/artifact/779b2568-07d3-4521-8cea-3badc5cca14f
