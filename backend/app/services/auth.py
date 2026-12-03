import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode, urlsplit
from uuid import UUID, uuid4

import httpx
import jwt
from fastapi import Request, Response
from jwt import PyJWKClient
from sqlalchemy import case, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.iam import GoogleIdentity, LoginRateLimit, OAuthAttempt, RefreshSession, User
from app.services.access import load_principal
from app.services.audit import record

GOOGLE_ISSUER = "https://accounts.google.com"
GOOGLE_JWKS = PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", timeout=5)


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def now():
    return datetime.now(UTC)


def require_configuration(settings):
    if len(settings.session_signing_key.get_secret_value()) < 32:
        raise AppError(503, "AUTH_NOT_CONFIGURED", "Konfigurasi sesi belum tersedia.")
    if settings.app_env == "production" and (
        not settings.frontend_url.startswith("https://")
        or not settings.google_redirect_uri.startswith("https://")
    ):
        raise AppError(503, "AUTH_NOT_CONFIGURED", "Autentikasi produksi memerlukan HTTPS.")


def require_google(settings):
    require_configuration(settings)
    if not settings.google_client_id or not settings.google_client_secret.get_secret_value():
        raise AppError(503, "AUTH_NOT_CONFIGURED", "Login Google belum dikonfigurasi.")


def limit_login(session, request, settings):
    key = hmac.new(
        settings.session_signing_key.get_secret_value().encode(),
        (request.client.host if request.client else "unknown").encode(),
        hashlib.sha256,
    ).hexdigest()
    window = now().replace(second=0, microsecond=0)
    window -= timedelta(minutes=window.minute % 5)
    stmt = insert(LoginRateLimit).values(key_hash=key, window_start=window, count=1)
    stmt = stmt.on_conflict_do_update(
        index_elements=[LoginRateLimit.key_hash],
        set_={
            "updated_at": func.now(),
            "window_start": window,
            "count": case(
                (LoginRateLimit.window_start == window, LoginRateLimit.count + 1), else_=1
            ),
        },
    ).returning(LoginRateLimit.count)
    count = session.scalar(stmt)
    session.commit()
    if count > 20:
        raise AppError(429, "RATE_LIMITED", "Terlalu banyak percobaan. Coba beberapa menit lagi.")


def start_google(session: Session, request: Request):
    settings = request.app.state.settings
    require_google(settings)
    limit_login(session, request, settings)
    state, nonce, verifier = (secrets.token_urlsafe(48) for _ in range(3))
    session.add(
        OAuthAttempt(
            state_hash=digest(state),
            nonce_hash=digest(nonce),
            code_verifier=verifier,
            expires_at=now() + timedelta(minutes=10),
        )
    )
    session.commit()
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    )
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(
        {
            "client_id": settings.google_client_id,
            "redirect_uri": settings.google_redirect_uri,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "nonce": nonce,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
            "prompt": "select_account",
        }
    )
    return state, url


def exchange_google_code(settings, code, verifier):
    try:
        with httpx.Client(timeout=10) as client:
            response = client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "client_id": settings.google_client_id,
                    "client_secret": settings.google_client_secret.get_secret_value(),
                    "redirect_uri": settings.google_redirect_uri,
                    "grant_type": "authorization_code",
                    "code": code,
                    "code_verifier": verifier,
                },
            )
            response.raise_for_status()
            token = response.json()["id_token"]
        key = GOOGLE_JWKS.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            audience=settings.google_client_id,
            issuer=[GOOGLE_ISSUER, "accounts.google.com"],
            options={
                "require": ["iss", "sub", "aud", "exp", "iat", "nonce", "email", "email_verified"]
            },
        )
        if claims.get("azp", settings.google_client_id) != settings.google_client_id:
            raise ValueError("invalid authorized party")
        return claims
    except (httpx.HTTPError, jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise AppError(
            401, "GOOGLE_LOGIN_FAILED", "Identitas Google tidak dapat diverifikasi."
        ) from None


def consume_google_attempt(session, request, state: str):
    settings = request.app.state.settings
    require_google(settings)
    if not state or not hmac.compare_digest(
        digest(state), digest(request.cookies.get("pilar_oauth_state", ""))
    ):
        raise AppError(401, "INVALID_OAUTH_STATE", "Percobaan login tidak valid atau kedaluwarsa.")
    attempt = session.scalar(
        select(OAuthAttempt).where(OAuthAttempt.state_hash == digest(state)).with_for_update()
    )
    if not attempt or attempt.consumed_at or attempt.expires_at <= now():
        raise AppError(401, "INVALID_OAUTH_STATE", "Percobaan login tidak valid atau kedaluwarsa.")
    attempt.consumed_at = now()
    verifier, nonce_hash = attempt.code_verifier, attempt.nonce_hash
    attempt.code_verifier = "consumed"
    session.commit()  # A failed/replayed callback cannot reuse a login attempt.
    return verifier, nonce_hash


def complete_google(session, request, state: str, code: str):
    settings = request.app.state.settings
    verifier, nonce_hash = consume_google_attempt(session, request, state)
    claims = exchange_google_code(settings, code, verifier)
    if claims.get("email_verified") is not True or not hmac.compare_digest(
        digest(str(claims.get("nonce", ""))), nonce_hash
    ):
        raise AppError(401, "GOOGLE_LOGIN_FAILED", "Identitas Google tidak dapat diverifikasi.")
    identity = session.scalar(
        select(GoogleIdentity).where(
            GoogleIdentity.issuer == GOOGLE_ISSUER, GoogleIdentity.subject == claims["sub"]
        )
    )
    if identity:
        user = session.get(User, identity.user_id)
    else:
        user = session.scalar(
            select(User).where(User.email == claims["email"].lower()).with_for_update()
        )
        if user and user.active:
            # Google is authoritative for Gmail and verified Workspace accounts.
            if not (str(claims["email"]).lower().endswith("@gmail.com") or claims.get("hd")):
                raise AppError(
                    403,
                    "ACCOUNT_NOT_ALLOWED",
                    "Akun Google ini memerlukan verifikasi administrator.",
                )
            if session.scalar(select(GoogleIdentity.id).where(GoogleIdentity.user_id == user.id)):
                raise AppError(403, "ACCOUNT_NOT_ALLOWED", "Akun tidak memiliki akses PILAR.")
            session.add(
                GoogleIdentity(user_id=user.id, issuer=GOOGLE_ISSUER, subject=claims["sub"])
            )
    if not user or not user.active:
        raise AppError(403, "ACCOUNT_NOT_ALLOWED", "Akun tidak memiliki akses PILAR.")
    token, csrf, refresh = create_session(session, user.id, settings)
    record(session, user.id, "auth.login", "users", user.id, request.state.request_id)
    session.commit()
    return token, csrf, refresh


def create_session(session, user_id, settings, family_id=None, expires_at=None):
    token, csrf = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
    row = RefreshSession(
        user_id=user_id,
        family_id=family_id or uuid4(),
        token_hash=digest(token),
        csrf_hash=digest(csrf),
        expires_at=expires_at or now() + timedelta(days=settings.refresh_token_days),
    )
    session.add(row)
    session.flush()
    return token, csrf, row


def access_token(settings, refresh):
    issued = now()
    return jwt.encode(
        {
            "sub": str(refresh.user_id),
            "sid": str(refresh.id),
            "iat": issued,
            "exp": issued + timedelta(minutes=settings.access_token_minutes),
            "iss": "pilar",
            "aud": "pilar-api",
            "jti": str(uuid4()),
        },
        settings.session_signing_key.get_secret_value(),
        algorithm="HS256",
    )


def set_session_cookies(response: Response, settings, token, csrf, refresh):
    secure = settings.app_env == "production"
    max_age = max(0, int((refresh.expires_at - now()).total_seconds()))
    response.set_cookie(
        "pilar_refresh",
        token,
        httponly=True,
        secure=secure,
        samesite="lax",
        path=settings.api_prefix + "/auth",
        max_age=max_age,
    )
    response.set_cookie(
        "pilar_csrf", csrf, httponly=False, secure=secure, samesite="lax", path="/", max_age=max_age
    )


def csrf_check(request, row):
    settings = request.app.state.settings
    origin = request.headers.get("origin", "")
    frontend = urlsplit(settings.frontend_url)
    expected = f"{frontend.scheme}://{frontend.netloc}"
    supplied = request.headers.get("X-CSRF-Token", "")
    cookie = request.cookies.get("pilar_csrf", "")
    if (
        origin != expected
        or not supplied
        or not hmac.compare_digest(digest(supplied), digest(cookie))
        or not hmac.compare_digest(digest(supplied), row.csrf_hash)
    ):
        raise AppError(403, "CSRF_FAILED", "Permintaan sesi tidak valid.")


def cookie_session(session, request):
    token = request.cookies.get("pilar_refresh", "")
    row = session.scalar(
        select(RefreshSession).where(RefreshSession.token_hash == digest(token)).with_for_update()
    )
    if not row:
        raise AppError(401, "SESSION_INVALID", "Silakan masuk menggunakan akun Google.")
    csrf_check(request, row)
    return row


def revoke_family(session, family_id):
    session.execute(
        update(RefreshSession)
        .where(RefreshSession.family_id == family_id, RefreshSession.revoked_at.is_(None))
        .values(revoked_at=now())
    )


def family_revoked(session, family_id):
    return (
        session.scalar(
            select(RefreshSession.id)
            .where(RefreshSession.family_id == family_id, RefreshSession.revoked_at.is_not(None))
            .limit(1)
        )
        is not None
    )


def rotate_session(session, request):
    settings = request.app.state.settings
    require_configuration(settings)
    old = cookie_session(session, request)
    user = session.get(User, old.user_id)
    if (
        old.used_at
        or old.revoked_at
        or old.expires_at <= now()
        or not user
        or not user.active
        or family_revoked(session, old.family_id)
    ):
        revoke_family(session, old.family_id)
        record(
            session,
            old.user_id,
            "auth.refresh_rejected",
            "users",
            old.user_id,
            request.state.request_id,
        )
        session.commit()  # Revocation must survive the error response.
        raise AppError(401, "SESSION_INVALID", "Sesi berakhir. Silakan masuk kembali.")
    old.used_at = now()
    result = create_session(session, user.id, settings, old.family_id, old.expires_at)
    session.commit()
    return result


def authenticate(session, request):
    settings = request.app.state.settings
    require_configuration(settings)
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise AppError(401, "UNAUTHENTICATED", "Silakan masuk menggunakan akun Google.")
    try:
        claims = jwt.decode(
            auth[7:],
            settings.session_signing_key.get_secret_value(),
            algorithms=["HS256"],
            issuer="pilar",
            audience="pilar-api",
            options={"require": ["sub", "sid", "iat", "exp", "jti"]},
        )
        row = session.get(RefreshSession, UUID(claims["sid"]))
        user = session.get(User, UUID(claims["sub"]))
    except (jwt.PyJWTError, ValueError, TypeError, KeyError):
        raise AppError(401, "SESSION_INVALID", "Sesi tidak valid. Silakan masuk kembali.") from None
    if (
        not row
        or not user
        or row.user_id != user.id
        or not user.active
        or row.revoked_at
        or row.expires_at <= now()
        or family_revoked(session, row.family_id)
    ):
        raise AppError(401, "SESSION_INVALID", "Sesi berakhir. Silakan masuk kembali.")
    return load_principal(session, user)
