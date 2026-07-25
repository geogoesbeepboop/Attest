"""Hermetic by default: unit tests use in-memory sinks/writers and never touch
the network or a database. Tests that genuinely need Postgres are marked
@pytest.mark.db; gate.sh brings the compose db up before running them."""

import pytest
import sqlalchemy

from attest.config import settings


@pytest.fixture(scope="session")
def db_engine() -> sqlalchemy.Engine:
    engine = sqlalchemy.create_engine(settings.database_url)
    try:
        with engine.connect():
            pass
    except Exception as exc:  # pragma: no cover
        pytest.fail(
            f"Postgres unreachable at {settings.database_url} — gate.sh starts it via "
            f"docker compose; db-marked tests must never silently skip. ({exc})"
        )
    return engine
