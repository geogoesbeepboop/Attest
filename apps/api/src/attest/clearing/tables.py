from sqlalchemy import BigInteger, Column, DateTime, Numeric, Table, Text, func
from sqlalchemy.dialects.postgresql import JSONB

from attest.metadata import metadata

# Double-entry: every usage posting balances a debit and a credit; reversals are
# new postings, never edits (same immutability doctrine as facts).
entries = Table(
    "entries",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("tenant", Text, nullable=False),
    Column("debit_account", Text, nullable=False),
    Column("credit_account", Text, nullable=False),
    Column("amount", Numeric, nullable=False),
    Column("currency", Text, nullable=False, default="USD"),
    Column("ref", JSONB, nullable=False, default=dict),
    Column("idempotency_key", Text, nullable=False, unique=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    schema="clearing",
)
