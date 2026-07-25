# Scout / Ask Agent — anatomy card

Consumer-facing orchestrator: the "Ask" surface. Routes questions to fact-store
queries, flux drill-downs, and policy lookups; streams answers with in-stream verified
citations. Chat is the veneer; the close is the product. Fleet-wide invariants in
`README.md` apply.

| | |
|---|---|
| Facing | **Consumer** |
| Blast-radius tier | T1 — strictly read-only; zero write scopes |
| Model routing | Small model for routing; frontier for answer synthesis |
| Warrant scopes | `facts:read`, `memos:read`, `rules:read` — **no write scope of any kind is in Scout's mandate** |

## The twelve questions

1. **Outcome.** A question about the close/flux/ledger becomes a routed, streamed,
   span-verified answer with drill-down links. Value measured by: routing accuracy
   (M-Clone's taxonomy transplanted), answer span-binding at 100% (Band 1), and
   deflection (questions answered without a human analyst).
2. **Runtime authorization.** None needed: Scout's mandate contains zero
   side-effectful scopes, enforced by Warrant (deny-by-default means the absence of a
   scope *is* the gate). L0 planted test: Scout attempting any write tool is denied +
   receipted. Answers pass the same span verifier as Flux (fails closed per span).
3. **Eval and dependency versions.** L2: routing accuracy on the versioned question
   set (deterministic grader: expected route); span-binding pinned (Band 1);
   answer-quality rubric judged, human-calibrated (Band 2). L3 from launch: sampled
   production Q&A review, because real user phrasing is the distribution shift risk.
4. **Loop and state.** GATHER (classify question → route: fact query / flux
   drill-down / policy lookup / out-of-scope) → DECIDE (compose answer plan over
   routed results) → ACT (stream answer with span protocol). `max_turns` = 3
   (multi-hop questions decompose into sequential routed reads). Out-of-scope or
   unroutable → honest refusal with what it *can* answer — refusal is a first-class
   outcome, not a failure.
5. **Inputs and egress.** Hostile input: **the user's question itself** (public demo
   deployment) plus every retrieved string. Prompt-injection posture: retrieved rows
   are data; a question may not change Scout's mandate, routing table, or verifier
   behavior; injection attempts are golden cases (both in-question and in-data).
   Egress: the streamed answer is the only channel; spans verified in-stream.
6. **Memory.** Fleet doctrine — none. Conversation context lives in the session
   transcript only, which dies with the session; nothing persists.
7. **Tools and child authority.** Routed read tools via ToolBroker. Sub-calls (the
   routed queries) inherit read-only scopes and a slice of the remaining budget —
   the anatomy's children-inherit-less rule is structural here.
8. **Human involvement and graduation.** Autonomous within its read-only mandate from
   day one — that is the designed ceiling. No promotion path (nothing to promote
   into); documented as a decision. Demotion path: routing-accuracy drift quarantines
   the route (falls back to "here's the relevant view" links, never wrong answers).
9. **Budget and latency.** Per question: ≤ 40k tokens, ≤ $0.50, ≤ 60 s to final
   token, ≤ 3 routed reads. Ceiling → answer completes with what's verified so far +
   explicit truncation notice. Per-session: ≤ $3 (public-demo abuse control, enforced
   by Clearing metering).
10. **Observability.** Fleet standard + route decision recorded per question — the
    routing confusion matrix is computed from the ledger.
11. **Durability.** Questions are stateless request/response; a dropped stream is
    simply re-asked (idempotent reads, no partial side effects possible).
12. **Failure, termination, concurrency, compensation.** Provider failure mid-stream →
    stream closes with an explicit error event (the SSE envelope has a typed error),
    UI offers retry. Non-convergence (route churn) → `ESCALATED(non_convergence)` →
    fallback links. No compensation needed: no side effects exist. Concurrency is
    per-session serialized; cross-session load is bounded by Clearing metering.
