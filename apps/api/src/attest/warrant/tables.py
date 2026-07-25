from sqlalchemy import BigInteger, Boolean, Column, DateTime, Integer, Table, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID

from attest.metadata import metadata

# A mandate is a human-signed grant of scopes to an agent. Skeleton: the live
# registry is code (scopes.py); this table is the receipted history of grants,
# populated when mandate changes become runtime-configurable (the change itself
# is receipted — AUTOMATION_BOUNDARY promotion mechanism, part 4).
mandates = Table(
    "mandates",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("agent", Text, nullable=False),
    Column("scope", Text, nullable=False),
    Column("granted_by", Text, nullable=False),
    Column("granted_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    Column("revoked_at", DateTime(timezone=True)),
    schema="warrant",
)

# Every ToolBroker dispatch — allowed, denied, or unknown-tool — leaves exactly
# one receipt. Per-run hash chain: (seq, prev_signature) are inside the signed
# payload, so deletion/reordering within a run breaks verify_chain.
receipts = Table(
    "receipts",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("run_id", UUID(as_uuid=True), nullable=False),
    Column("agent", Text, nullable=False),
    Column("tool", Text, nullable=False),
    Column("scope", Text, nullable=False),
    Column("allowed", Boolean, nullable=False),
    Column("reason", Text, nullable=False),
    Column("args_digest", Text, nullable=False),
    Column("seq", Integer, nullable=False),
    Column("prev_signature", Text),
    Column("signature", Text, nullable=False),
    Column("meta", JSONB, nullable=False, default=dict),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    schema="warrant",
)
