"""clearing — outward-facing revenue plane: x402-metered usage, double-entry
billing ledger, refusal-as-unbilled. Owns the `clearing` Postgres schema.

Skeleton: schema + interface only. Metering implementations land with the first
billable surface (Scout, Phase 4)."""

from typing import Protocol


class Meter(Protocol):
    def record(self, tenant: str, meter: str, quantity: int, idempotency_key: str) -> None:
        """Record usage. Idempotent by key. A refused/unverified output is never
        metered — refusal-as-unbilled is a product guarantee, not a courtesy."""
        ...
