"""The model routing table — config-versioned so anatomy Q3 ("which model
produced this result?") is answerable per run from the ledger alone.

Decision #16 (2026-07-24): small model for adjudication/routing, frontier for
synthesis. Values are the current Claude tiers; upgrades qualify through the
eval gate (M=3 consecutive), never by editing this file casually — the version
string below is recorded on every ledger event.
"""

from dataclasses import dataclass

ROUTING_VERSION = "2026-07-24.1"

SMALL = "claude-haiku-4-5-20251001"
# Anthropic publishes claude-sonnet-5 as an undated id; Q3 pinning is completed
# at runtime by recording the API's resolved model version on each model-call
# ledger event (Phase 2). Until then this string + ROUTING_VERSION is the pin.
FRONTIER = "claude-sonnet-5"


@dataclass(frozen=True)
class Route:
    model_id: str
    purpose: str


ROUTES: dict[str, Route] = {
    "extraction.text_page": Route(SMALL, "cell extraction, text-layer pages"),
    "extraction.image_page": Route(FRONTIER, "cell extraction, image-only pages (vision)"),
    "entity_resolution.adjudicate": Route(SMALL, "hard-pair verdicts (distillation target)"),
    "reconciliation.residual": Route(SMALL, "residual match + break classification"),
    "flux.synthesize": Route(FRONTIER, "variance narratives (span protocol)"),
    "policy.rerank": Route(SMALL, "retrieval rerank"),
    "policy.rationale": Route(FRONTIER, "flag rationale synthesis"),
    "scout.route": Route(SMALL, "question routing"),
    "scout.answer": Route(FRONTIER, "answer synthesis (span protocol)"),
    "copilot.propose": Route(FRONTIER, "close proposals (Phase 3)"),
}
