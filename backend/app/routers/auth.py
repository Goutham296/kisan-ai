from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app.config import Settings
from app.dependencies import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    get_auth_service,
    get_optional_session,
    get_settings_dep,
)
from app.schemas import AuthStatusResponse, PinLoginRequest
from app.services.auth_service import AuthService, RateLimitExceededError, SessionInfo

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _client_key(request: Request) -> str:
    # Use direct peer IP rather than trusting arbitrary client-supplied X-Forwarded-For
    return request.client.host if request.client else "unknown"


def _set_session_cookies(
    response: Response,
    token: str,
    session: SessionInfo,
    settings: Settings,
) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_ttl_seconds,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=session.csrf_token,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_ttl_seconds,
        path="/",
    )


@router.get("/me", response_model=AuthStatusResponse)
def get_auth_status(
    auth: AuthService = Depends(get_auth_service),
    session: Optional[SessionInfo] = Depends(get_optional_session),
) -> AuthStatusResponse:
    return AuthStatusResponse(
        authenticated=session is not None,
        role=session.role if session else None,
        pin_configured=auth.is_pin_configured(),
        csrf_token=session.csrf_token if session else None,
        expires_at=session.expires_at if session else None,
    )


@router.post("/setup-pin", response_model=AuthStatusResponse, status_code=201)
def setup_owner_pin(
    payload: PinLoginRequest,
    response: Response,
    auth: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings_dep),
) -> AuthStatusResponse:
    try:
        auth.setup_owner_pin(payload.pin)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    token, session = auth.create_session_token("owner")
    _set_session_cookies(response, token, session, settings)
    return AuthStatusResponse(
        authenticated=True,
        role="owner",
        pin_configured=True,
        csrf_token=session.csrf_token,
        expires_at=session.expires_at,
    )


@router.post("/login", response_model=AuthStatusResponse)
def owner_pin_login(
    payload: PinLoginRequest,
    request: Request,
    response: Response,
    auth: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings_dep),
) -> AuthStatusResponse:
    if not auth.is_pin_configured():
        raise HTTPException(
            status_code=400,
            detail="Owner PIN is not configured yet. Complete first-time PIN setup first.",
        )
    try:
        ok = auth.authenticate_owner_pin(payload.pin, _client_key(request))
    except RateLimitExceededError as exc:
        raise HTTPException(
            status_code=429,
            detail=str(exc),
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc

    if not ok:
        raise HTTPException(status_code=401, detail="Invalid 6-digit owner PIN.")

    token, session = auth.create_session_token("owner")
    _set_session_cookies(response, token, session, settings)
    return AuthStatusResponse(
        authenticated=True,
        role="owner",
        pin_configured=True,
        csrf_token=session.csrf_token,
        expires_at=session.expires_at,
    )


@router.post("/demo-login", response_model=AuthStatusResponse)
def judge_demo_login(
    response: Response,
    auth: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings_dep),
) -> AuthStatusResponse:
    """Enter the isolated synthetic Judge Demo Mode (never touches real shop data)."""
    token, session = auth.create_session_token("demo")
    _set_session_cookies(response, token, session, settings)
    return AuthStatusResponse(
        authenticated=True,
        role="demo",
        pin_configured=auth.is_pin_configured(),
        csrf_token=session.csrf_token,
        expires_at=session.expires_at,
    )


@router.post("/logout", response_model=AuthStatusResponse)
def logout(
    response: Response,
    auth: AuthService = Depends(get_auth_service),
    session: Optional[SessionInfo] = Depends(get_optional_session),
) -> AuthStatusResponse:
    if session is not None:
        auth.revoke_session(session)
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")
    return AuthStatusResponse(
        authenticated=False,
        role=None,
        pin_configured=auth.is_pin_configured(),
    )
