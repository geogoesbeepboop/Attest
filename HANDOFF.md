# Handoff — Attest (as of 2026-07-25)

Written at the close of the ideation/Phase-0 workspace ("tbd", renamed
`geogoesbeepboop/Attest`). A new session in any project can resume from this
file + `CLAUDE.md` (auto-read when this repo is the session's source).

## Where things stand

- **Decision:** Build the Attest Stack — Attest core + Warrant + Flightdeck +
  Clearing. Reached over 6 ideation rounds (alternatives: Grid Desk fallback
  retired unfired; Workpaper, Interchange, Steward, DealDesk·Buyer, SignalGraph,
  RateMap archived — full cards in the board's version history).
- **Kill test: PASSED and CLOSED.** Expense-side linkage ~98.9% (Parks) /
  ~99.8% (NYPD) of FY2026 dollars at agency × budget_code. Parks' apparent gap
  was entirely capital contracts ($597.8M at 0.0%), which map to the capital
  plan by design. Details: `phase0/kill_test_report.md`.
- **Cut by pre-committed rule:** object/category classification (Oklahoma test:
  payee→category lookup 94.8%, circular). Exception Queue scopes to
  reconciliation + entity resolution.
- **Locked doctrines:** value thesis (decisions with dollars attached; Findings
  Ledger), two-band eval reporting + escalation-rate KPI, automation boundary
  (`AUTOMATION_BOUNDARY.md`), Clearing = revenue plane + internal tooling for
  customer-facing teams.

## Next steps (in order)

1. **Planning round: eval layer + architecture deep dive.** Pre-seeded
   requirements: two-band eval split; escalation rate at fixed error budget as
   headline KPI; expense/capital flux scoping; AUTOMATION_BOUNDARY promotion
   criteria (set N, M, thresholds); backend/API/SSE/storage design; golden
   dataset + holdout-sealing scheme per agent.
2. Freeze Phase-0 deliverables: three versioned data contracts (transaction /
   budget line / reference) + fact-store schema; publish kill-test numbers as
   the first data-audit page content.
3. Optional breadth: run `phase0/kill_test.py` over 3–5 more agencies.
4. Phase 1 build: fact store + Ledger + Flux, no agents.

## Pointers

- Spec + decisions ledger: `IDEATION.md` (§0 is the living section)
- Automation floor: `AUTOMATION_BOUNDARY.md`
- Kill test: `phase0/kill_test.py`, results `phase0/kill_test_report.md`
- Design/decision board (updatable from any session via its URL):
  https://claude.ai/code/artifact/779b2568-07d3-4521-8cea-3badc5cca14f
- PR: #1 on `claude/applied-ai-agent-platform-6kv4fd` → `main`
