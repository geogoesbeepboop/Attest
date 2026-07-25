"""The thin custom loop (decision #3, 2026-07-24): gather → decide → act as an
explicit state machine we own, with max-turns, budget ceilings, and typed
escalation states. Every transition is a run-ledger event."""
