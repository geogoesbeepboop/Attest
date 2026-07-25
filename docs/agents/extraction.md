# Extraction Agent — anatomy card

Background agent. Structured extraction of budget PDFs / ACFR schedules into typed
tables conforming to the plan data contract. Fleet-wide invariants in `README.md`
apply; this card states the agent-specific answers.

| | |
|---|---|
| Facing | Background |
| Blast-radius tier | T1 — writes only quarantinable staging rows |
| Model routing | Small model for text-layer pages; frontier vision for image-only pages (routing-table versioned in Flightdeck) |
| Warrant scopes | `docs:read`, `staging.extraction:write` — nothing else |

## The twelve questions

1. **Outcome.** Budget PDFs and ACFR supporting schedules become typed rows in the
   plan data contract. Value measured by: cell-level precision/recall against the
   Socrata overlap, and % of pages auto-accepted without human touch.
2. **Runtime authorization.** No irreversible actions exist. Writes land in
   `staging.extraction_*` behind the data contract; contract violations quarantine
   (deterministic code path, tested with planted malformed rows). Promotion of staging
   → facts is a separate deterministic pipeline step, never this agent.
3. **Eval and dependency versions.** L0: contract tests + quarantine tests. L2:
   cell-level P/R on golden pages; sealed holdout = pages whose case-ids carry the
   sealed prefix, encrypted in `holdouts/`. Every run records model id, prompt hash,
   contract version, routing-table version. A model upgrade qualifies by beating the
   incumbent on the golden set across M=3 consecutive gates without Band-1 regression.
4. **Loop and state.** Per page: GATHER (fetch page content) → DECIDE (extract cells
   with per-cell confidence) → ACT (write staging rows tagged with confidence).
   `max_turns` = 3 per page (re-prompt on contract-shape failure). Low-confidence
   cells → `ESCALATED(low_confidence)` → Exception Queue as propose-only items.
5. **Inputs and egress.** Hostile input: PDF text is attacker-influenceable (vendor
   names and free-text appear inside schedules). Egress: staging rows only — no
   external calls, no messages. Injection golden cases: pages with instruction-shaped
   text in cells must extract verbatim as data, never alter agent behavior.
6. **Memory.** Fleet doctrine — none.
7. **Tools.** `fetch_document(doc_id)`, `write_staging_cells(rows)` via ToolBroker.
   Credentials touch: Postgres only. No child agents.
8. **Human involvement and graduation.** Today: high-confidence cells auto-accept into
   staging (still behind contract + quarantine); low-confidence cells require EQ
   approval. Graduation: auto-accept threshold lowers per boundary defaults
   (N=200 / ≥98% / M=3 on cell precision). Demotion: contract-violation spike or gate
   regression re-raises the bar automatically.
9. **Budget and latency.** Per run (one document): ≤ 300k tokens, ≤ $2, ≤ 20 min
   wall-clock, ≤ 3 retries/page, concurrency 4 pages. Ceiling hit →
   `ESCALATED(budget)`, partial progress preserved (see 11).
10. **Observability.** Fleet standard; per-page ledger events carry doc hash + page
    number, so any staged cell replays to the exact page and model call.
11. **Durability.** Checkpoint per page: idempotency key `(doc_content_hash, page_no)`.
    A fresh process distinguishes states by querying staging + ledger for the key:
    absent = not started; ledger-open = in progress (lease expired → safe to retake);
    staged = complete. Re-runs skip completed pages.
12. **Failure, termination, concurrency, compensation.** Provider refusal / timeout on
    a page → page marked `FAILED(provider)`, surfaces amber on the Close Board
    ingestion row; the document completes with a page-level gap report, never a
    silent partial. Lease per document prevents concurrent duplicate extraction.
    Undo: staging rows for a `(doc, page)` are deletable/replaceable until promoted;
    promoted facts are immutable — correction is a new fact version, never an edit.
