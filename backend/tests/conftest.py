import os

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.core.database import Database
from app.main import create_app


@pytest.fixture
def settings():
    return Settings(
        _env_file=None,
        database_url="postgresql+psycopg://unused@127.0.0.1:1/pilar_unit",
        app_env="test",
        cors_origins=["http://localhost:5173"],
        session_signing_key="test-only-signing-key-with-at-least-32-characters",
    )


@pytest.fixture
def app(settings):
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def postgres_url():
    raw = os.environ.get("TEST_DATABASE_URL")
    if not raw:
        pytest.skip("Set TEST_DATABASE_URL to a separate real PostgreSQL database ending in _test")
    # This fixture never drops a database or schema. Still refuse application DBs.
    Settings(_env_file=None, database_url=raw)
    url = make_url(raw)
    if not url.database or not url.database.endswith("_test"):
        pytest.fail("TEST_DATABASE_URL database name must end in _test")
    try:
        application_url = make_url(Settings().database_url.get_secret_value())
    except ValidationError:
        application_url = None
    if application_url and url.database == application_url.database:
        pytest.fail("Test database name must differ from application DATABASE_URL")
    return raw


@pytest.fixture
def postgres_database(postgres_url):
    database = Database(Settings(_env_file=None, database_url=postgres_url))
    yield database
    database.dispose()
