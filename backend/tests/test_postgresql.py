from types import SimpleNamespace

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import inspect, text

from alembic import command
from app.core.config import ROOT, Settings
from app.core.database import get_session
from app.main import create_app

pytestmark = pytest.mark.integration


def test_migration_from_empty_baseline_and_idempotent_upgrade(postgres_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    config = Config(str(ROOT / "backend/alembic.ini"))
    command.upgrade(config, "head")
    command.upgrade(config, "head")
    app = create_app(Settings(_env_file=None, database_url=postgres_url, app_env="test"))
    with TestClient(app) as client:
        with app.state.database.engine.connect() as connection:
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                "9515b0298513"
            )
            assert {"users", "regions", "user_assignments", "audit_logs"}.issubset(
                inspect(connection).get_table_names()
            )
        assert client.get("/api/v1/health/ready").status_code == 200
    command.check(config)
    # Migration roundtrip only on the explicitly guarded test database, never the application DB.
    command.downgrade(config, "base")
    command.upgrade(config, "head")


def test_real_postgresql_readiness(postgres_url):
    app = create_app(Settings(_env_file=None, database_url=postgres_url, app_env="test"))
    with TestClient(app) as client:
        response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready", "checks": {"database": "ok"}}


def test_session_rolls_back_and_is_not_reused(postgres_database):
    request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(database=postgres_database))
    )
    dependency = get_session(request)
    first = next(dependency)
    first.execute(text("CREATE TEMP TABLE pilar_rollback_probe (value integer)"))
    first.execute(text("INSERT INTO pilar_rollback_probe VALUES (42)"))
    dependency.close()
    second_dependency = get_session(request)
    second = next(second_dependency)
    try:
        assert first is not second
        assert second.scalar(text("SELECT to_regclass('pg_temp.pilar_rollback_probe')")) is None
        assert second.scalar(text("SHOW timezone")) == "UTC"
        assert int(second.scalar(text("SHOW statement_timeout")).removesuffix("s")) == 3
    finally:
        second_dependency.close()


def test_unreachable_postgresql_returns_503(settings):
    # A genuine failed psycopg connection, independent of mocks.
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v1/health/live").status_code == 200
        assert client.get("/api/v1/health/ready").status_code == 503
