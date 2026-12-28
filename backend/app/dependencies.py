from __future__ import annotations

import hmac
import threading
import time
from collections import OrderedDict
from pathlib import Path
from typing import Optional

_DEMO_REPO_LOCK = threading.Lock()

from fastapi import Depends, HTTPException, Request

from app.config import Settings
from app.repositories.base import ShopRepository
from app.repositories.sqlite_repo import SQLiteShopRepository
from app.services.auth_service import AuthService, SessionInfo
from app.services.gemini_service import GeminiVoiceParser
from app.services.shop_service import ShopService

SESSION_COOKIE_NAME = "kisan_session"
CSRF_COOKIE_NAME = "kisan_csrf"


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_auth_service(request: Request) -> AuthService:
    return request.app.state.auth_service


def get_optional_session(
    request: Request,
    auth: AuthService = Depends(get_auth_service),
) -> Optional[SessionInfo]:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    return auth.verify_session_token(token)


def require_session(
    session: Optional[SessionInfo] = Depends(get_optional_session),
) -> SessionInfo:
    if session is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Sign in with your 6-digit owner PIN or enter Judge Demo Mode.",
        )
    return session


def require_csrf(
    request: Request,
    session: SessionInfo = Depends(require_session),
) -> SessionInfo:
    header_token = request.headers.get("X-CSRF-Token", "")
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME, "")
    if (
        not header_token
        or not cookie_token
        or not hmac.compare_digest(header_token, session.csrf_token)
        or not hmac.compare_digest(cookie_token, session.csrf_token)
    ):
        raise HTTPException(status_code=403, detail="Invalid or missing CSRF token.")
    return session


def _remove_demo_db_files(demo_dir: Path, safe_id: str) -> None:
    """Safely remove SQLite files (main + WAL/SHM) for an evicted or expired judge demo session."""
    for suffix in ("", "-wal", "-shm"):
        target = demo_dir / f"demo_{safe_id}.db{suffix}"
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass


def _prune_demo_sessions(
    demo_cache: OrderedDict[str, ShopRepository],
    last_used: dict[str, float],
    demo_dir: Path,
    max_sessions: int,
    ttl_seconds: int,
    now: float,
) -> None:
    """Evict expired demo sessions and enforce bounded LRU capacity (P1-2)."""
    expired_keys = [
        k
        for k, ts in list(last_used.items())
        if k != "default" and ts > 0 and (now - ts) > ttl_seconds
    ]
    for k in expired_keys:
        demo_cache.pop(k, None)
        last_used.pop(k, None)
        _remove_demo_db_files(demo_dir, k)

    # Enforce max capacity (evict oldest non-default sessions first)
    while len(demo_cache) >= max_sessions:
        evict_key = next((k for k in demo_cache.keys() if k != "default"), None)
        if evict_key is None:
            break
        demo_cache.pop(evict_key, None)
        last_used.pop(evict_key, None)
        _remove_demo_db_files(demo_dir, evict_key)


def get_repo(
    request: Request,
    session: SessionInfo = Depends(require_session),
) -> ShopRepository:
    """Route demo sessions to a per-judge isolated, bounded LRU demo database; owner sessions to real repo."""
    if session.role == "demo":
        dsid = session.demo_session_id or "default"
        safe_id = "".join(ch for ch in dsid if ch.isalnum())[:24] or "default"
        demo_cache: OrderedDict[str, ShopRepository] = request.app.state.demo_repos
        last_used: dict[str, float] = request.app.state.demo_repo_last_used
        settings: Settings = request.app.state.settings
        demo_dir = Path(settings.demo_sessions_dir)
        now = time.time()

        with _DEMO_REPO_LOCK:
            if safe_id in demo_cache:
                prev_ts = last_used.get(safe_id, 0.0)
                if safe_id != "default" and prev_ts > 0 and (now - prev_ts) > settings.demo_session_ttl_seconds:
                    demo_cache.pop(safe_id, None)
                    last_used.pop(safe_id, None)
                    _remove_demo_db_files(demo_dir, safe_id)
                else:
                    demo_cache.move_to_end(safe_id)
                    if safe_id != "default":
                        last_used[safe_id] = now
                    return demo_cache[safe_id]

            _prune_demo_sessions(
                demo_cache=demo_cache,
                last_used=last_used,
                demo_dir=demo_dir,
                max_sessions=max(1, settings.max_demo_sessions),
                ttl_seconds=max(1, settings.demo_session_ttl_seconds),
                now=now,
            )
            demo_dir.mkdir(parents=True, exist_ok=True)
            repo = SQLiteShopRepository(db_path=str(demo_dir / f"demo_{safe_id}.db"))
            repo.seed_if_empty(seed_demo_orders=True)
            demo_cache[safe_id] = repo
            last_used[safe_id] = now
            return repo
    return request.app.state.repo


def get_shop_service(repo: ShopRepository = Depends(get_repo)) -> ShopService:
    return ShopService(repo=repo)


def get_voice_parser(request: Request) -> GeminiVoiceParser:
    return request.app.state.voice_parser
