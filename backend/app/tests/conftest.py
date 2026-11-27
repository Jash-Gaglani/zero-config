"""
Shared pytest fixtures.
Uses a fresh temp-file SQLite database per test session (not :memory:).
"""
import os
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session

from app.db import Base
from app import models
from app.seed.seed import run_seed_if_empty as seed


@pytest.fixture(scope="session")
def db_engine(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("db") / "test.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False, "timeout": 15},
    )

    @event.listens_for(engine, "connect")
    def _pragmas(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA busy_timeout=15000")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.close()

    Base.metadata.create_all(bind=engine)
    with Session(engine) as db:
        seed(db)
    yield engine
    Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def db(db_engine):
    with Session(db_engine) as session:
        yield session
        session.rollback()


@pytest.fixture()
def assert_fk_enabled(db):
    """Assert that PRAGMA foreign_keys is ON (P0 requirement)."""
    result = db.execute(text("PRAGMA foreign_keys")).scalar()
    assert result == 1, "PRAGMA foreign_keys must be ON"
