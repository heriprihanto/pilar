from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from app.api.dependencies import Actor, Db
from app.schemas.iam import user_data
from app.services import auth
from app.services.audit import record

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.get("/config")
def config(request: Request):
    try:
        auth.require_google(request.app.state.settings)
        available = True
    except auth.AppError:
        available = False
    return {"google_available": available}


@router.get("/google/start")
def google_start(request: Request, session: Db):
    state, url = auth.start_google(session, request)
    response = RedirectResponse(url, status_code=302)
    response.set_cookie(
        "pilar_oauth_state",
        state,
        httponly=True,
        secure=request.app.state.settings.app_env == "production",
        samesite="lax",
        path=request.app.state.settings.api_prefix + "/auth",
        max_age=600,
    )
    return response


@router.get("/google/callback")
def google_callback(
    request: Request,
    session: Db,
    state: str = Query(min_length=1, max_length=256),
    code: str | None = Query(default=None, min_length=1, max_length=4096),
    error: str | None = Query(default=None, max_length=256),
):
    if error or not code:
        auth.consume_google_attempt(session, request, state)
        settings = request.app.state.settings
        response = RedirectResponse(
            settings.frontend_url + "/login?error=google_cancelled", status_code=303
        )
        response.delete_cookie("pilar_oauth_state", path=settings.api_prefix + "/auth")
        return response
    token, csrf, refresh = auth.complete_google(session, request, state, code)
    settings = request.app.state.settings
    response = RedirectResponse(settings.frontend_url + "/auth/callback", status_code=303)
    auth.set_session_cookies(response, settings, token, csrf, refresh)
    response.delete_cookie("pilar_oauth_state", path=settings.api_prefix + "/auth")
    return response


@router.post("/refresh")
def refresh(request: Request, response: Response, session: Db):
    token, csrf, row = auth.rotate_session(session, request)
    settings = request.app.state.settings
    auth.set_session_cookies(response, settings, token, csrf, row)
    return {
        "access_token": auth.access_token(settings, row),
        "token_type": "bearer",
        "expires_in": settings.access_token_minutes * 60,
    }


@router.post("/logout", status_code=204)
def logout(request: Request, session: Db):
    row = auth.cookie_session(session, request)
    auth.revoke_family(session, row.family_id)
    record(session, row.user_id, "auth.logout", "users", row.user_id, request.state.request_id)
    session.commit()
    response = Response(status_code=204)
    response.delete_cookie("pilar_refresh", path=request.app.state.settings.api_prefix + "/auth")
    response.delete_cookie("pilar_csrf", path="/")
    return response


@router.get("/me")
def me(actor: Actor):
    return {
        **user_data(actor.user),
        "assignments": [
            {"role_code": g.role, "region_id": g.region_id, "permissions": sorted(g.permissions)}
            for g in actor.grants
        ],
    }
