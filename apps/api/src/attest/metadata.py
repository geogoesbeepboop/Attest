"""Single SQLAlchemy MetaData for the monolith.

Each internal package declares its own tables (hard interfaces at package level),
but they share one MetaData so Alembic sees the whole database. Schema separation
is enforced by the `schema=` argument on every table — one Postgres schema per
layer: staging, facts, labels, run_ledger, warrant, flightdeck, clearing.
"""

from sqlalchemy import MetaData

SCHEMAS = ("staging", "facts", "labels", "run_ledger", "warrant", "flightdeck", "clearing")

metadata = MetaData()
