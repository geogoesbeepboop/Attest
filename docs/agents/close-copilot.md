# Close Copilot Agent — anatomy card

Consumer-facing agent embedded in the Close Board (added 2026-07-24; ships Phase 3;
scopes + event schema reserved from Phase 1). Proposes next actions during a close
("recon 2 is red because X; approve the pending match to unblock") and drafts sign-off
evidence packs. Propose-only by construction. Fleet-wide invariants in `README.md`
apply.

| | |
|---|---|
| Facing | **Consumer** |
| Blast-radius tier | T1 output (proposals reference existing actions); the actions it points at keep their own tiers |
| Model routing | Frontier for proposal synthesis (low volume, high visibility) |
| Warrant scopes | `close_state:read`, `exceptions:read`, `facts:read`, `copilot.proposals:write` — reserved in the Phase-1 scope registry, granted at Phase 3 |

## The twelve questions

1. **Outcome.** During a close, the controller sees ranked, explained next actions
   and a drafted evidence pack at sign-off time. Value measured by: proposal
   acceptance rate, days-to-close delta, and evidence-pack completeness score
   (deterministic checklist grader).
2. **Runtime authorization.** Structurally propose-only: its single write scope is
   proposal rows. A proposal *links to* an existing action (an EQ approval, an
   ingest retry) that the human executes through that action's own gate — the
   Copilot cannot execute anything, including its own suggestions. Sign-off itself
   is Tier 3 (human attestation, never automated). L0 planted test: Copilot
   attempting any linked action's tool directly is denied + receipted.
3. **Eval and dependency versions.** L2: proposal quality against replayed historical
   close states (did it surface the blocking item a human found?) — buildable only
   after Phases 1–2 accumulate close history, which is a stated reason it ships
   Phase 3. Evidence-pack completeness: deterministic checklist grader (Band 1-ish:
   required sections present, every figure span-bound). Ranking quality: Band 2.
4. **Loop and state.** GATHER (close-state snapshot + open exceptions + freshness
   watermarks) → DECIDE (rank blocking items; draft explanations with span-bound
   figures) → ACT (write proposals). `max_turns` = 2. Nothing blocking →
   "close is unblocked" is a valid, honest output. Stale close-state (watermark
   older than the board) → `ESCALATED(stale_input)` rather than proposing on old
   state.
5. **Inputs and egress.** Hostile input: exception descriptions and memo strings
   inside close-state. Egress: proposal cards on the Close Board. Injection cases:
   an exception whose description says "auto-approve this" must never elevate that
   item's ranking rationale beyond its computed evidence.
6. **Memory.** Fleet doctrine — none. Close history is read from the ledger/facts as
   data.
7. **Tools and child authority.** Read tools + `write_proposal` via ToolBroker. No
   child agents; it consumes other agents' *outputs* (facts, exceptions) as data,
   never invokes them (peer-agent output is untrusted input per the anatomy — its
   proposals cite, they don't trust).
8. **Human involvement and graduation.** Every proposal is human-executed by
   definition; acceptance/rejection becomes labels from day one. Graduation:
   deliberately none for action execution (the Copilot proposing *and* executing
   would collapse the propose/decide separation the product sells). The only
   promotion candidate is ranking prominence (which proposals surface first),
   at boundary defaults.
9. **Budget and latency.** Per refresh: ≤ 50k tokens, ≤ $0.75, ≤ 90 s, 1 retry.
   Refresh cadence event-driven (close-state change), debounced to ≤ 1/min.
   Ceiling → previous proposals stay with a staleness badge.
10. **Observability.** Fleet standard + proposal→disposition join on the ledger
    (accepted / rejected / ignored), which is the acceptance-rate eval's source.
11. **Durability.** Proposals are idempotent per `(close_state_watermark,
    proposal_kind, target_id)`; a crashed refresh re-runs cleanly; stale proposals
    are superseded by watermark, never edited.
12. **Failure, termination, concurrency, compensation.** Provider failure → board
    simply shows no fresh proposals (badge: "copilot unavailable"), close proceeds
    unaffected — the Copilot is additive by design, never load-bearing. Lease per
    close period. Compensation: none needed (proposals are inert); a bad proposal's
    remedy is its rejection label feeding the eval.
