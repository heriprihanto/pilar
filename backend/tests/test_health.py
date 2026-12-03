from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.database import get_session
from app.main import create_app


def test_live_does_not_need_database(client):
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert UUID(response.headers["X-Request-ID"])
    assert response.headers["Cache-Control"] == "no-store"


def test_request_id_is_preserved_or_replaced(client):
    request_id = str(uuid4())
    assert (
        client.get("/api/v1/health/live", headers={"X-Request-ID": request_id}).headers[
            "X-Request-ID"
        ]
        == request_id
    )
    invalid = client.get("/api/v1/health/live", headers={"X-Request-ID": "invalid"})
    assert UUID(invalid.headers["X-Request-ID"])


def test_database_failure_is_503_without_details(app):
    class UnavailableSession:
        def execute(self, _statement):
            raise OperationalError("sensitive SQL", {}, Exception("private-password"))

    app.dependency_overrides[get_session] = lambda: UnavailableSession()
    with TestClient(app) as client:
        response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["code"] == "SERVICE_NOT_READY"
    assert response.json()["request_id"] == response.headers["X-Request-ID"]
    assert "private-password" not in response.text
    assert "sensitive SQL" not in response.text


def test_unknown_resources_and_methods_return_structured_errors(client):
    for path, method, status in [
        ("/api/v1/not-implemented", "get", 404),
        ("/api/v1/health/live", "post", 405),
    ]:
        response = getattr(client, method)(path)
        assert response.status_code == status
        assert set(response.json()) == {"code", "message", "details", "request_id"}


def test_unhandled_error_has_no_exception_details(app):
    @app.get("/_test_error")
    def raise_error():
        raise RuntimeError("private-google-secret")

    with TestClient(app) as client:
        response = client.get("/_test_error")
    assert response.status_code == 500
    assert response.json()["code"] == "INTERNAL_ERROR"
    assert "private-google-secret" not in response.text


def test_validation_does_not_echo_input(app):
    @app.get("/_test_validation")
    def validate(value: int):
        return value

    with TestClient(app) as client:
        response = client.get("/_test_validation?value=private-token")
    assert response.status_code == 422
    assert "private-token" not in response.text


def test_cors_allowlist(client):
    allowed = client.get("/api/v1/health/live", headers={"Origin": "http://localhost:5173"})
    denied = client.get("/api/v1/health/live", headers={"Origin": "https://untrusted.example"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in denied.headers


def test_prefix_is_configurable(settings):
    app = create_app(settings.model_copy(update={"api_prefix": "/custom/api"}))
    with TestClient(app) as client:
        assert client.get("/custom/api/health/live").status_code == 200
        assert client.get("/api/v1/health/live").status_code == 404


def test_production_docs_are_disabled(settings):
    app = create_app(settings.model_copy(update={"app_env": "production"}))
    with TestClient(app) as client:
        assert client.get("/api/v1/docs").status_code == 404
        assert client.get("/api/v1/openapi.json").status_code == 404
