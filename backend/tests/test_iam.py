import base64
from datetime import timedelta
from io import BytesIO
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import jwt
import pytest
from alembic.config import Config
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from openpyxl import Workbook
from pydantic import SecretStr
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from alembic import command
from app.core.config import ROOT
from app.main import create_app
from app.models.iam import GoogleIdentity, RefreshSession, Region, Role, User, UserAssignment
from app.services import auth
from app.services.administration import bootstrap
from app.services.region_import import HEADERS

pytestmark = pytest.mark.integration


@pytest.fixture
def iam(postgres_url, postgres_database, settings, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    command.upgrade(Config(str(ROOT / "backend/alembic.ini")), "head")
    with postgres_database.engine.connect() as connection:
        transaction = connection.begin()
        sessions = sessionmaker(
            bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
        )
        configuration = settings.model_copy(
            update={
                "database_url": SecretStr(postgres_url),
                "google_client_id": "test-google-client",
                "google_client_secret": SecretStr("test-only-secret"),
            }
        )
        app = create_app(configuration)
        app.state.database.sessions = sessions
        with sessions() as session:
            city = Region(level="CITY", code="CITY", name="Kota uji")
            session.add(city)
            session.flush()
            branches = []
            for code in ["A", "B"]:
                parent = city
                branch = []
                for level in ["DISTRICT", "VILLAGE", "RW", "RT"]:
                    node = Region(
                        parent_id=parent.id, level=level, code=code + level, name="Wilayah uji"
                    )
                    session.add(node)
                    session.flush()
                    branch.append(node)
                    parent = node
                branches.append(branch)
            session.commit()
        with TestClient(app) as client:
            yield SimpleNamespace(
                client=client,
                app=app,
                settings=configuration,
                sessions=sessions,
                city=city,
                a=branches[0],
                b=branches[1],
            )
        transaction.rollback()


def user(iam, role="SUPERADMIN", region=None):
    with iam.sessions() as session:
        row = User(email=f"test-{uuid4().hex}@gmail.com", display_name="Pengguna pengujian")
        session.add(row)
        session.flush()
        if role:
            role_row = session.scalar(select(Role).where(Role.code == role))
            session.add(
                UserAssignment(
                    user_id=row.id, role_id=role_row.id, region_id=region.id if region else None
                )
            )
        _, _, refresh = auth.create_session(session, row.id, iam.settings)
        session.commit()
        token = auth.access_token(iam.settings, refresh)
    return row, {"Authorization": "Bearer " + token}


def cookies(iam, user_id):
    with iam.sessions() as session:
        token, csrf, row = auth.create_session(session, user_id, iam.settings)
        session.commit()
    return token, csrf, row


def cookie_headers(token, csrf):
    return {
        "Cookie": f"pilar_refresh={token}; pilar_csrf={csrf}",
        "X-CSRF-Token": csrf,
        "Origin": "http://localhost:5173",
    }


def test_protected_routes_deny_unauthenticated(iam):
    for path in ["/users", "/roles", "/regions", "/regions/tree", "/audit-logs"]:
        assert iam.client.get("/api/v1" + path).status_code == 401


def test_cross_region_read_and_mutation_denied(iam):
    _, headers = user(iam, "RT_OPERATOR", iam.a[-1])
    assert iam.client.get(f"/api/v1/regions/{iam.b[-1].id}", headers=headers).status_code == 404
    assert (
        iam.client.patch(
            f"/api/v1/regions/{iam.b[-1].id}", headers=headers, json={"name": "Tidak boleh"}
        ).status_code
        == 403
    )
    result = iam.client.get("/api/v1/regions", headers=headers).json()
    assert [r["id"] for r in result["items"]] == [str(iam.a[-1].id)]
    assert iam.client.get("/api/v1/users", headers=headers).status_code == 403


def test_multiple_assignments_and_permission_scope_not_combined(iam):
    account, headers = user(iam, "DISTRICT_VALIDATOR", iam.a[0])
    with iam.sessions() as session:
        role = session.scalar(select(Role).where(Role.code == "LEADER_VIEWER"))
        session.add(UserAssignment(user_id=account.id, role_id=role.id, region_id=iam.b[-1].id))
        session.commit()
    result = iam.client.get("/api/v1/auth/me", headers=headers).json()
    assert len(result["assignments"]) == 2
    assert iam.client.get(f"/api/v1/regions/{iam.b[-1].id}", headers=headers).status_code == 200
    assert (
        iam.client.patch(
            f"/api/v1/regions/{iam.b[-1].id}", headers=headers, json={"name": "Tidak"}
        ).status_code
        == 403
    )


def test_superadmin_does_not_have_validator_permission(iam):
    _, headers = user(iam)
    result = iam.client.get("/api/v1/auth/me", headers=headers).json()
    assert not any(
        p.startswith("submission.approve") for a in result["assignments"] for p in a["permissions"]
    )


def test_admin_crud_assignment_and_disable_revokes_existing_access(iam):
    _, admin = user(iam)
    target, target_headers = user(iam, "RT_OPERATOR", iam.a[-1])
    created = iam.client.post(
        "/api/v1/users",
        headers=admin,
        json={"email": "new-operator@gmail.com", "display_name": "Akun uji"},
    )
    assert created.status_code == 201
    target_id = created.json()["id"]
    assert (
        iam.client.post(
            f"/api/v1/users/{target_id}/assignments",
            headers=admin,
            json={"role_code": "RW_VALIDATOR", "region_id": str(iam.a[-1].id)},
        ).status_code
        == 409
    )
    assert (
        iam.client.post(
            f"/api/v1/users/{target_id}/assignments",
            headers=admin,
            json={"role_code": "RT_OPERATOR", "region_id": str(iam.a[-1].id)},
        ).status_code
        == 201
    )
    assert (
        iam.client.patch(
            f"/api/v1/users/{target.id}", headers=admin, json={"active": False}
        ).status_code
        == 200
    )
    assert iam.client.get("/api/v1/auth/me", headers=target_headers).status_code == 401


def test_last_superadmin_cannot_be_disabled(iam):
    account, headers = user(iam)
    response = iam.client.patch(
        f"/api/v1/users/{account.id}", headers=headers, json={"active": False}
    )
    assert response.status_code == 409
    assert response.json()["code"] == "LAST_ADMIN"


def test_revoke_sessions_blocks_access_immediately(iam):
    _, admin = user(iam)
    account, headers = user(iam, "RT_OPERATOR", iam.a[-1])
    assert (
        iam.client.post(f"/api/v1/users/{account.id}/revoke-sessions", headers=admin).status_code
        == 204
    )
    assert iam.client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_refresh_rotation_and_reuse_revokes_family(iam):
    account, _ = user(iam)
    token, csrf, _ = cookies(iam, account.id)
    response = iam.client.post("/api/v1/auth/refresh", headers=cookie_headers(token, csrf))
    assert response.status_code == 200
    access = response.json()["access_token"]
    new_token = response.cookies["pilar_refresh"]
    assert new_token != token
    assert (
        iam.client.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + access}).status_code
        == 200
    )
    assert (
        iam.client.post("/api/v1/auth/refresh", headers=cookie_headers(token, csrf)).status_code
        == 401
    )
    assert (
        iam.client.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + access}).status_code
        == 401
    )


@pytest.mark.parametrize("failure", ["no_header", "wrong_origin", "wrong_csrf"])
def test_refresh_csrf_rejected(iam, failure):
    account, _ = user(iam)
    token, csrf, _ = cookies(iam, account.id)
    headers = cookie_headers(token, csrf)
    if failure == "no_header":
        headers.pop("X-CSRF-Token")
    elif failure == "wrong_origin":
        headers["Origin"] = "https://untrusted.example"
    else:
        headers["X-CSRF-Token"] = "bad"
    assert iam.client.post("/api/v1/auth/refresh", headers=headers).status_code == 403


def test_logout_revokes_access(iam):
    account, _ = user(iam)
    token, csrf, refresh = cookies(iam, account.id)
    access = auth.access_token(iam.settings, refresh)
    assert (
        iam.client.post("/api/v1/auth/logout", headers=cookie_headers(token, csrf)).status_code
        == 204
    )
    assert (
        iam.client.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + access}).status_code
        == 401
    )


def test_google_state_nonce_pkce_and_no_automatic_account(iam, monkeypatch):
    account, _ = user(iam)
    response = iam.client.get("/api/v1/auth/google/start", follow_redirects=False)
    assert response.status_code == 302
    params = parse_qs(urlsplit(response.headers["location"]).query)
    assert params["code_challenge_method"] == ["S256"]
    assert "test-only-secret" not in response.headers["location"]
    claims = {
        "sub": "google-test-subject",
        "email": account.email,
        "email_verified": True,
        "nonce": params["nonce"][0],
    }
    monkeypatch.setattr(auth, "exchange_google_code", lambda *_: claims)
    state = params["state"][0]
    callback = iam.client.get(
        "/api/v1/auth/google/callback",
        params={"state": state, "code": "test-code"},
        follow_redirects=False,
    )
    assert callback.status_code == 303
    assert "pilar_refresh" in callback.cookies
    assert "access_token" not in callback.headers["location"]
    assert (
        iam.client.get(
            "/api/v1/auth/google/callback", params={"state": state, "code": "test-code"}
        ).status_code
        == 401
    )
    with iam.sessions() as session:
        assert session.scalar(select(GoogleIdentity.user_id)) == account.id


@pytest.mark.parametrize("failure", ["state", "nonce", "email", "unregistered"])
def test_google_rejects_invalid_identity(iam, monkeypatch, failure):
    account, _ = user(iam)
    response = iam.client.get("/api/v1/auth/google/start", follow_redirects=False)
    params = parse_qs(urlsplit(response.headers["location"]).query)
    claims = {
        "sub": "test-subject",
        "email": account.email,
        "email_verified": True,
        "nonce": params["nonce"][0],
    }
    if failure == "nonce":
        claims["nonce"] = "wrong"
    if failure == "email":
        claims["email_verified"] = False
    if failure == "unregistered":
        claims["email"] = "unregistered@gmail.com"
    monkeypatch.setattr(auth, "exchange_google_code", lambda *_: claims)
    callback = iam.client.get(
        "/api/v1/auth/google/callback",
        params={"state": "bad" if failure == "state" else params["state"][0], "code": "test"},
        follow_redirects=False,
    )
    assert callback.status_code in [401, 403]


@pytest.mark.parametrize("failure", ["valid", "audience", "expiry", "issuer", "signature"])
def test_google_jwt_cryptographic_verification(settings, monkeypatch, failure):
    settings = settings.model_copy(update={"google_client_id": "test-google-client"})
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    claims = {
        "iss": auth.GOOGLE_ISSUER,
        "sub": "test-sub",
        "aud": settings.google_client_id,
        "iat": auth.now(),
        "exp": auth.now() + timedelta(minutes=5),
        "nonce": "nonce",
        "email": "verified@gmail.com",
        "email_verified": True,
    }
    if failure == "audience":
        claims["aud"] = "other-client"
    if failure == "expiry":
        claims["exp"] = auth.now() - timedelta(minutes=1)
    if failure == "issuer":
        claims["iss"] = "https://attacker.example"
    token = jwt.encode(claims, other if failure == "signature" else key, algorithm="RS256")

    class FakeClient:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def post(self, *_, **__):
            return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"id_token": token})

    monkeypatch.setattr(auth.httpx, "Client", lambda **_: FakeClient())
    monkeypatch.setattr(
        auth.GOOGLE_JWKS,
        "get_signing_key_from_jwt",
        lambda _: SimpleNamespace(key=key.public_key()),
    )
    if failure == "valid":
        assert auth.exchange_google_code(settings, "code", "verifier")["sub"] == "test-sub"
    else:
        with pytest.raises(auth.AppError):
            auth.exchange_google_code(settings, "code", "verifier")


def workbook(rows):
    book = Workbook()
    book.active.title = "Wilayah"
    book.active.append(HEADERS)
    for row in rows:
        book.active.append(row)
    buffer = BytesIO()
    book.save(buffer)
    book.close()
    return base64.b64encode(buffer.getvalue()).decode()


def test_region_constraints_scope_and_audit(iam):
    _, headers = user(iam)
    assert (
        iam.client.post(
            "/api/v1/regions",
            headers=headers,
            json={
                "level": "RT",
                "parent_id": str(iam.city.id),
                "code": "BAD",
                "name": "Salah induk",
            },
        ).status_code
        == 409
    )
    assert (
        iam.client.patch(
            f"/api/v1/regions/{iam.city.id}", headers=headers, json={"parent_id": str(iam.a[-1].id)}
        ).status_code
        == 409
    )
    assert (
        iam.client.patch(
            f"/api/v1/regions/{iam.city.id}", headers=headers, json={"active": False}
        ).status_code
        == 409
    )
    assert (
        iam.client.patch(
            f"/api/v1/regions/{iam.b[-1].id}", headers=headers, json={"active": False}
        ).status_code
        == 200
    )
    result = iam.client.get("/api/v1/audit-logs", headers=headers)
    assert result.status_code == 200 and result.json()["total"] > 0
    with iam.sessions() as session:
        with pytest.raises(IntegrityError):
            session.execute(text("DELETE FROM audit_logs"))
        session.rollback()


def test_region_import_preview_atomicity_and_idempotency(iam):
    _, headers = user(iam)
    file = workbook(
        [
            ["DISTRICT", "NEW", "Kecamatan uji", "CITY"],
            ["VILLAGE", "V", "Kelurahan uji", "CITY/NEW"],
        ]
    )
    preview = iam.client.post(
        "/api/v1/regions/import/preview", headers=headers, json={"file_base64": file}
    )
    assert preview.status_code == 200 and preview.json()["create_count"] == 2
    payload = {"file_base64": file, "file_hash": preview.json()["file_hash"]}
    assert (
        iam.client.post("/api/v1/regions/import/commit", headers=headers, json=payload).json()[
            "create_count"
        ]
        == 2
    )
    assert (
        iam.client.post("/api/v1/regions/import/commit", headers=headers, json=payload).json()[
            "create_count"
        ]
        == 0
    )
    badfile = workbook([["DISTRICT", "NEW2", "Baru", "CITY"], ["RT", "BAD", "Salah", "CITY"]])
    failed = iam.client.post(
        "/api/v1/regions/import/preview", headers=headers, json={"file_base64": badfile}
    ).json()
    assert failed["errors"]
    assert (
        iam.client.post(
            "/api/v1/regions/import/commit",
            headers=headers,
            json={"file_base64": badfile, "file_hash": failed["file_hash"]},
        ).status_code
        == 422
    )
    with iam.sessions() as session:
        assert not session.scalar(select(Region.id).where(Region.code == "NEW2"))


def test_import_outside_scope_and_formula_rejected(iam):
    _, headers = user(iam, "CITY_ADMIN", iam.city)
    formula = workbook([["DISTRICT", "D", "=1+1", "CITY"]])
    assert (
        iam.client.post(
            "/api/v1/regions/import/preview", headers=headers, json={"file_base64": formula}
        ).status_code
        == 422
    )
    outside = workbook([["CITY", "OTHER", "Kota lain", ""]])
    result = iam.client.post(
        "/api/v1/regions/import/preview", headers=headers, json={"file_base64": outside}
    )
    assert result.json()["errors"]


def test_bootstrap_is_one_time(iam):
    with iam.sessions() as session:
        bootstrap(session, "bootstrap-test@gmail.com", "Administrator uji")
        with pytest.raises(auth.AppError):
            bootstrap(session, "second@gmail.com", "Kedua")


def test_google_start_is_rate_limited(iam):
    for _ in range(20):
        assert (
            iam.client.get("/api/v1/auth/google/start", follow_redirects=False).status_code == 302
        )
    assert iam.client.get("/api/v1/auth/google/start", follow_redirects=False).status_code == 429


def test_assignment_revocation_applies_to_existing_session(iam):
    _, admin = user(iam)
    account, headers = user(iam, "RT_OPERATOR", iam.a[-1])
    assignments = iam.client.get(f"/api/v1/users/{account.id}/assignments", headers=admin).json()
    assignment_id = assignments[0]["id"]
    assert (
        iam.client.patch(
            f"/api/v1/users/{account.id}/assignments/{assignment_id}",
            headers=admin,
            json={"active": False},
        ).status_code
        == 200
    )
    assert iam.client.get("/api/v1/regions", headers=headers).status_code == 403


def test_duplicate_regions_and_preserved_inactive_history(iam):
    _, headers = user(iam)
    payload = {
        "level": "RT",
        "parent_id": str(iam.a[-2].id),
        "code": iam.a[-1].code,
        "name": "Duplikat",
    }
    assert iam.client.post("/api/v1/regions", headers=headers, json=payload).status_code == 409
    target = iam.b[-1].id
    assert (
        iam.client.patch(
            f"/api/v1/regions/{target}", headers=headers, json={"active": False}
        ).status_code
        == 200
    )
    assert iam.client.get(f"/api/v1/regions/{target}", headers=headers).json()["active"] is False
    assert iam.client.delete(f"/api/v1/regions/{target}", headers=headers).status_code == 405


def test_template_download_is_protected_and_has_required_headers(iam):
    _, headers = user(iam)
    response = iam.client.get("/api/v1/regions/import/template", headers=headers)
    assert response.status_code == 200
    from openpyxl import load_workbook

    book = load_workbook(BytesIO(base64.b64decode(response.json()["file_base64"])), read_only=True)
    assert tuple(next(book["Wilayah"].iter_rows(values_only=True))) == HEADERS
    book.close()


def test_concurrent_refresh_one_rotation_then_family_revoked(
    postgres_url, postgres_database, settings
):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    configuration = settings.model_copy(update={"database_url": SecretStr(postgres_url)})
    with postgres_database.sessions() as session:
        account = User(email=f"concurrency-{uuid4().hex}@gmail.com", display_name="Uji concurrency")
        session.add(account)
        session.flush()
        token, csrf, _ = auth.create_session(session, account.id, configuration)
        session.commit()
    barrier = Barrier(2)

    applications = [create_app(configuration) for _ in range(2)]

    def rotate(application):
        with TestClient(application) as client:
            barrier.wait(timeout=10)
            response = client.post("/api/v1/auth/refresh", headers=cookie_headers(token, csrf))
            return response.status_code, response.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(rotate, application) for application in applications]
        results = [f.result(timeout=15) for f in futures]
    assert sorted(code for code, _ in results) == [200, 401]
    access = next(body["access_token"] for code, body in results if code == 200)
    with TestClient(create_app(configuration)) as client:
        assert (
            client.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + access}).status_code
            == 401
        )


def test_google_cancellation_consumes_state(iam):
    response = iam.client.get("/api/v1/auth/google/start", follow_redirects=False)
    state = parse_qs(urlsplit(response.headers["location"]).query)["state"][0]
    cancelled = iam.client.get(
        "/api/v1/auth/google/callback",
        params={"state": state, "error": "access_denied"},
        follow_redirects=False,
    )
    assert cancelled.status_code == 303
    assert cancelled.headers["location"].endswith("/login?error=google_cancelled")
    assert (
        iam.client.get(
            "/api/v1/auth/google/callback", params={"state": state, "code": "test"}
        ).status_code
        == 401
    )


def test_revoked_family_blocks_even_a_row_not_individually_revoked(iam):
    account, _ = user(iam)
    _, _, first = cookies(iam, account.id)
    with iam.sessions() as session:
        token, csrf, second = auth.create_session(
            session, account.id, iam.settings, first.family_id
        )
        session.get(RefreshSession, first.id).revoked_at = auth.now()
        session.commit()
        access = auth.access_token(iam.settings, second)
    assert (
        iam.client.get("/api/v1/auth/me", headers={"Authorization": "Bearer " + access}).status_code
        == 401
    )
    assert (
        iam.client.post("/api/v1/auth/refresh", headers=cookie_headers(token, csrf)).status_code
        == 401
    )
