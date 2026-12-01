"""Engine and session management.

- SQLite (dev/test) and PostgreSQL (production) via DATABASE_URL.
- SQLite: PRAGMA foreign_keys=ON so ON DELETE CASCADE is enforced.
- Sessions are always closed; failures roll back.
- No credentials are ever logged.
"""

import logging
from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.db.base import Base
import app.models  # noqa: F401  (register models on Base.metadata)

logger = logging.getLogger(__name__)


def create_database_engine(database_url: str) -> Engine:
    """Create an engine with settings appropriate for the backend."""
    if database_url.startswith("sqlite"):
        engine = create_engine(database_url, connect_args={"check_same_thread": False})

        @event.listens_for(engine, "connect")
        def _enable_sqlite_fk(dbapi_connection, connection_record):  # noqa: ANN001
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        return engine
    return create_engine(database_url, pool_pre_ping=True)


@lru_cache
def get_engine() -> Engine:
    """Cached engine bound to the configured DATABASE_URL."""
    return create_database_engine(get_settings().DATABASE_URL)


@lru_cache
def get_session_factory() -> sessionmaker[Session]:
    """Cached session factory bound to the default engine."""
    return sessionmaker(bind=get_engine(), expire_on_commit=False, autoflush=False)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: yield a session, roll back on error, always close."""
    db = get_session_factory()()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db(engine: Engine | None = None) -> None:
    """Create tables from metadata (development/test convenience).

    Production environments must use Alembic migrations instead.
    """
    target = engine or get_engine()
    Base.metadata.create_all(bind=target)
    logger.info("Database tables ensured")
