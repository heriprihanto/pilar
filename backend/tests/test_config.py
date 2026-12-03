import pytest
from pydantic import ValidationError

from app.core.config import Settings


@pytest.mark.parametrize(
    "url",
    ["sqlite:///test.db", "postgresql://localhost/db", "postgresql+psycopg://localhost", "bad"],
)
def test_rejects_non_postgresql_or_missing_database(url):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=url)


def test_secrets_are_not_represented():
    settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://user:private-password@localhost/pilar",
        google_client_secret="private-google-secret",
    )
    assert "private-password" not in repr(settings)
    assert "private-google-secret" not in repr(settings)
    assert "private-password" not in settings.model_dump_json()


@pytest.mark.parametrize("prefix", ["api/v1", "/api/v1/", "/", "/api?key=x", "//api"])
def test_invalid_prefix(settings, prefix):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=settings.database_url, api_prefix=prefix)


@pytest.mark.parametrize(
    "origin", ["*", "https://*.example.com", "https://example.com/path", "https://user@host"]
)
def test_cors_requires_explicit_origins(settings, origin):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=settings.database_url, cors_origins=[origin])


def test_environment_configuration(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://localhost/pilar")
    monkeypatch.setenv("API_PREFIX", "/custom/api")
    monkeypatch.setenv("CORS_ORIGINS", '["https://pilar.example"]')
    settings = Settings(_env_file=None)
    assert settings.api_prefix == "/custom/api"
    assert settings.cors_origins == ["https://pilar.example"]
