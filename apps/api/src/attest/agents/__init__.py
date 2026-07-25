"""agents — the fleet's thin custom loops and the harness they run on.

ARCHITECTURE RULE (enforced by tests/test_architecture.py): nothing under this
package imports side-effectful clients (sqlalchemy, psycopg, httpx, anthropic)
directly. All side effects flow through the ToolBroker; all persistence flows
through injected LedgerWriter/ReceiptSink interfaces.
"""
