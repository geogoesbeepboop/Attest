"""flightdeck — inward-facing operability: run ledger, eval gates, drift, COGS.

Owns the `run_ledger` and `flightdeck` Postgres schemas. Faces inward (is the
agent good, what does it cost us); Clearing faces outward (was the customer
billed exactly right). Their join is per-analysis gross margin.
"""
