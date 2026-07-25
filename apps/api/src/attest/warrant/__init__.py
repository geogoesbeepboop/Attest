"""warrant — deny-by-default permission gateway: mandates, receipts, dual-auth.

Owns the `warrant` Postgres schema. In the modular monolith this is a code
boundary, not a process boundary (decision #14, 2026-07-24): its guarantees are
carried by the ToolBroker being the single dispatch path, the import-lint
architecture test, and the planted-bypass L0 tests — stated plainly, not
oversold.
"""
