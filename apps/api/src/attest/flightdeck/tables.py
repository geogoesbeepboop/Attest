from sqlalchemy import BigInteger, Column, DateTime, Integer, Numeric, Table, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID

from attest.metadata import metadata

# The immutable run ledger (IDEATION §4.4): every agent action is an append-only
# event. No UPDATE or DELETE path exists in code; the Trace view renders this.
events = Table(
    "events",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("run_id", UUID(as_uuid=True), nullable=False, index=True),
    Column("agent", Text, nullable=False),
    Column("seq", Integer, nullable=False),
    Column("event_type", Text, nullable=False),
    Column("payload", JSONB, nullable=False, default=dict),
    Column("model_id", Text),
    Column("prompt_hash", Text),
    Column("routing_version", Text),
    Column("cost_usd", Numeric),
    Column("latency_ms", Integer),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    schema="run_ledger",
)

# Transactional outbox for the public SSE feed: the ledger writer appends here
# in the same transaction. Consumption is broadcast — every SSE connection
# reads by its own id cursor (Last-Event-ID resume); rows are never mutated on
# read and are retained by age (Phase 1 housekeeping job).
outbox = Table(
    "outbox",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("envelope", JSONB, nullable=False),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    schema="run_ledger",
)

# One row per eval case per gate run — the two-band report is a query over this.
#
# NOT WRITTEN YET (2026-07-25). Run history lives in the committed
# apps/api/evals/history.jsonl instead: the CI evals job has no Postgres service
# and Actions has no persistent database, so a DB writer would need hosted infra
# that does not exist. This table awaits Phase 1a's deployed environment. It is
# also missing a run-identity column — "M consecutive gates" is unqueryable from
# it as shaped, which the JSONL's gate_run_id resolves. Do not add columns here
# speculatively; when a writer lands, reshape it against what the JSONL learned.
eval_runs = Table(
    "eval_runs",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("suite", Text, nullable=False),
    Column("band", Text, nullable=False),  # "guarantee" | "judgment"
    Column("case_id", Text, nullable=False),
    Column("passed", Text, nullable=False),  # "pass" | "fail" | "error"
    Column("score", Numeric),
    Column("model_id", Text),
    Column("judge_model_id", Text),
    Column("prompt_hash", Text),
    Column("dataset_version", Text, nullable=False),
    Column("scorer_version", Text, nullable=False),
    Column("env_fingerprint", Text),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    schema="flightdeck",
)
