"""
Connection/session management.

Reads DATABASE_URL from the environment so the same code works locally,
in CI, and in whatever container Riya wires up in docker-compose.

Example DATABASE_URL:
    postgresql+psycopg2://etl_user:etl_pass@localhost:5432/etl_db
"""

import os
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from models import Base

DEFAULT_DATABASE_URL = "postgresql+psycopg2://postgres:postgres@localhost:5432/etl_db"


def get_engine(database_url: str | None = None, echo: bool = False):
    url = database_url or os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)
    return create_engine(url, echo=echo, future=True)


def get_session_factory(engine=None):
    engine = engine or get_engine()
    return sessionmaker(bind=engine, expire_on_commit=False, future=True)


def init_db(engine=None):
    """Create all tables if they don't already exist (idempotent)."""
    engine = engine or get_engine()
    Base.metadata.create_all(engine)
    return engine


@contextmanager
def session_scope(session_factory=None):
    """Provide a transactional scope: commits on success, rolls back on error."""
    factory = session_factory or get_session_factory()
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


if __name__ == "__main__":
    # Convenience: `python db.py` creates the tables against DATABASE_URL.
    engine = init_db()
    print(f"Tables created (or already existed) at {engine.url}")
