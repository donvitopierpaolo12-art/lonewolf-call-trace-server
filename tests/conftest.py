"""Shared test fixtures: temporary SQLite database and API client."""

import os

import pytest

# Avoid creating the default development database while importing the app in tests.
os.environ.setdefault("CREATE_TABLES_ON_STARTUP", "false")
from fastapi.testclient import TestClient


def _reset_caches() -> None:
    from app.core.config import get_settings
    from app.db import session as session_mod

    get_settings.cache_clear()
    session_mod.get_engine.cache_clear()
    session_mod.get_session_factory.cache_clear()


@pytest.fixture()
def auth_env(tmp_path, monkeypatch):
    """Configure env: temp SQLite DB + two owner tokens."""
    db_url = f"sqlite:///{tmp_path}/test.db"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("OWNER_TOKENS", "token-a:owner-a,token-b:owner-b")
    monkeypatch.setenv("CREATE_TABLES_ON_STARTUP", "false")
    _reset_caches()
    yield {"db_url": db_url, "token_a": "token-a", "token_b": "token-b"}
    _reset_caches()


@pytest.fixture()
def no_auth_env(tmp_path, monkeypatch):
    """Configure env with NO owner tokens: data endpoints must be disabled."""
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/test.db")
    monkeypatch.setenv("OWNER_TOKENS", "")
    monkeypatch.setenv("CREATE_TABLES_ON_STARTUP", "false")
    _reset_caches()
    yield
    _reset_caches()


@pytest.fixture()
def db_engine(auth_env):
    from app.db.session import create_database_engine, init_db

    engine = create_database_engine(auth_env["db_url"])
    init_db(engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def session(db_engine):
    from app.db.session import get_session_factory

    factory = get_session_factory()
    s = factory()
    yield s
    s.close()


@pytest.fixture()
def client(db_engine):
    from app.db.session import get_db, get_session_factory
    from app.main import app

    def override_get_db():
        db = get_session_factory()()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
