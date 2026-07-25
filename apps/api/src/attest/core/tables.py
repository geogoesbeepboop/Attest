from sqlalchemy import (
    BigInteger,
    Column,
    Date,
    DateTime,
    Integer,
    Numeric,
    Table,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

from attest.metadata import metadata

# IDEATION §4.1: every figure the platform can ever assert. Facts are immutable —
# corrections are new versions (id + version unique), never in-place edits.
facts = Table(
    "facts",
    metadata,
    Column("id", Text, primary_key=True),
    Column("version", Integer, primary_key=True, default=1),
    Column("value", Numeric, nullable=False),
    Column("grain", JSONB, nullable=False),
    Column("formula", Text, nullable=False),
    Column("derived_from", ARRAY(Text), nullable=False, default=list),
    Column("source_rows", JSONB, nullable=False),
    Column("source_system", Text, nullable=False),
    Column("as_of", Date, nullable=False),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    schema="facts",
)

# Human adjudications — the labeling flywheel. Written only by the Exception Queue
# approval path (human decisions); consumed by promotion math and evals.
adjudications = Table(
    "adjudications",
    metadata,
    Column("id", BigInteger, primary_key=True, autoincrement=True),
    Column("task_type", Text, nullable=False),
    Column("item_ref", Text, nullable=False),
    Column("verdict", Text, nullable=False),
    Column("rationale", Text),
    Column("adjudicator", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    schema="labels",
)
