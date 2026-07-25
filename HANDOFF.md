# Handoff — Attest (as of 2026-07-24, groundwork round closed)

Resume from this file + `CLAUDE.md` (auto-read). The repo is now a build
monorepo; the ideation-era state below the line still applies as history.

## Where things stand

- **Groundwork round: CLOSED (2026-07-24).** The eval-layer + architecture
  planning round ran as four decision rounds; 16 dated decisions live in
  `docs/specs/2026-07-groundwork-architecture.md` (binding spec) and
  IDEATION.md §0. Highlights: modular monolith (FastAPI + Next, OpenAPI→TS
  drift gate), thin custom agent loops, ToolBroker chokepoint with signed
  receipts, Postgres-only, promotion at N=200/≥98%/M=3 (+ stricter overrides),
  0.5% error budget with fail-closed demotion, two-band eval runner with
  age-sealed holdouts (decrypt key CI-only), doctrines: no persistent agent
  memory, hostile-data posture. Close Copilot added as second consumer agent
  (Phase 3; scopes reserved).
- **Walking skeleton built and green:** `./gate.sh` (ruff, strict mypy,
  7-schema migration, 24 tests incl. planted-failure L0s, contract drift,
  web typecheck+build) and `./evals.sh` (Band 1 pinned 100%, Band 2 reported,
  Band-1 miss exits 1). PR: #2. Anatomy cards for all 7 agents in
  `docs/agents/` — built/reviewed against their cards from here on.
- **Open item (needs George, one command):** CI's evals job fails closed until
  the holdout decrypt key becomes a repo secret:
  `gh secret set ATTEST_HOLDOUT_KEY --repo geogoesbeepboop/Attest < ~/.config/attest/holdout.key`
  — then optionally delete the local key copy to make the seal airtight.

## Next steps (in order)

1. Merge PR #2 after the secret lands and CI is fully green.
2. **Phase 1 (next contract, in the spec):** ingest FY2024–26 checkbook +
   budget + actuals through versioned data contracts into the fact store;
   Ledger (virtualized grid) + Flux View (derivation-tree hovers); deploy
   Fly/Railway + Vercel. Freeze the three data contracts + fact-store schema
   as part of it (carried over from Phase-0 deliverables).
3. Optional breadth: run `phase0/kill_test.py` over 3–5 more agencies.

## Pointers

- Binding spec: `docs/specs/2026-07-groundwork-architecture.md`
- Anatomy cards: `docs/agents/` (README = fleet invariants)
- Automation floor: `AUTOMATION_BOUNDARY.md` (now with binding numbers)
- Kill test (closed): `phase0/`
- Design/decision board:
  https://claude.ai/code/artifact/779b2568-07d3-4521-8cea-3badc5cca14f

---

## Prior state (ideation era, for history)

- Attest Stack decision over 6 ideation rounds; kill test PASSED and CLOSED
  (expense-side linkage ~98.9% Parks / ~99.8% NYPD at agency × budget_code;
  Parks gap was $597.8M capital contracts by design). Classification cut by
  the Oklahoma rule. Value thesis, two-band reporting, automation boundary
  locked. PR #1 merged.
