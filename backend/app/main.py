from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings, get_settings
from app.repositories.base import ShopRepository
from app.repositories.firestore_repo import FirestoreShopRepository
from app.repositories.sqlite_repo import SQLiteShopRepository
from app.routers import auth, business, inventory, metrics, orders, voice
from app.services.auth_service import (
    AuthService,
    AuthStateStore,
    FirestoreAuthStateStore,
    SQLiteAuthStateStore,
)
from app.services.gemini_service import GeminiVoiceParser


def _build_repository(settings: Settings) -> ShopRepository:
    backend = settings.storage_backend.strip().lower()
    if backend == "firestore":
        return FirestoreShopRepository(
            project_id=settings.gcp_project_id,
            database=settings.firestore_database,
        )
    return SQLiteShopRepository(db_path=settings.sqlite_db_path)


def _build_auth_store(settings: Settings) -> AuthStateStore:
    backend = settings.storage_backend.strip().lower()
    if backend == "firestore":
        return FirestoreAuthStateStore(
            project_id=settings.gcp_project_id,
            database=settings.firestore_database,
        )
    return SQLiteAuthStateStore(auth_db_path=settings.sqlite_db_path)


def _validate_production_secrets(settings: Settings) -> None:
    """Refuse to start in production without OWNER_PIN_HASH and strong SESSION_SIGNING_KEY (C5)."""
    if settings.app_env.strip().lower() != "production":
        return
    if not settings.owner_pin_hash.strip():
        raise RuntimeError(
            "Startup blocked: OWNER_PIN_HASH is required when APP_ENV=production."
        )
    if len(settings.session_signing_key.strip()) < 32:
        raise RuntimeError(
            "Startup blocked: SESSION_SIGNING_KEY (>=32 chars) is required when APP_ENV=production."
        )


def _resolve_safe_static_file(dist_root: Path, full_path: str) -> Optional[Path]:
    """Strictly confine static serving inside dist_root (prevents path traversal & symlinks — C1)."""
    if not full_path or "\x00" in full_path or "\\" in full_path:
        return None
    cleaned = full_path.lstrip("/")
    if not cleaned or ".." in Path(cleaned).parts:
        return None
    resolved_root = dist_root.resolve()
    try:
        candidate = (resolved_root / cleaned).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not candidate.is_relative_to(resolved_root) or not candidate.is_file():
        return None
    return candidate


def create_app(
    settings: Optional[Settings] = None,
    repo: Optional[ShopRepository] = None,
    demo_repo: Optional[ShopRepository] = None,
    voice_parser: Optional[GeminiVoiceParser] = None,
    auth_service: Optional[AuthService] = None,
    frontend_dist_override: Optional[Path] = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    _validate_production_secrets(app_settings)

    app_repo = repo or _build_repository(app_settings)
    # Real owner DB never seeds synthetic demo orders (M5)
    app_repo.seed_if_empty(seed_demo_orders=False)

    app_auth = auth_service or AuthService(
        settings=app_settings,
        auth_db_path=app_settings.sqlite_db_path,
        store=_build_auth_store(app_settings),
    )

    app_parser = voice_parser or GeminiVoiceParser(
        api_key=app_settings.gemini_api_key,
        model=app_settings.gemini_model,
        timeout_seconds=app_settings.gemini_timeout_seconds,
    )

    is_prod = app_settings.app_env.strip().lower() == "production"
    app = FastAPI(
        title="Kisan AI — Telugu Voice Business Assistant",
        version="0.4.2",
        docs_url=None if is_prod else "/docs",
        redoc_url=None if is_prod else "/redoc",
        openapi_url=None if is_prod else "/openapi.json",
    )

    app.state.settings = app_settings
    app.state.repo = app_repo
    app.state.demo_repos = OrderedDict()
    app.state.demo_repo_last_used = {}
    if demo_repo is not None:
        app.state.demo_repos["default"] = demo_repo
        app.state.demo_repo_last_used["default"] = 0.0
    app.state.auth_service = app_auth
    app.state.voice_parser = app_parser

    @app.middleware("http")
    async def add_security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if is_prod:
            response.headers.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    if not is_prod:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.get("/api/health")
    def health() -> dict[str, object]:
        return {
            "status": "ok",
            "app": "Kisan AI",
            "storage_backend": app_settings.storage_backend,
            "gemini_configured": app_parser.is_configured,
            "gemini_model": app_parser.model,
        }

    app.include_router(auth.router)
    app.include_router(business.router)
    app.include_router(voice.router)
    app.include_router(orders.router)
    app.include_router(inventory.router)
    app.include_router(metrics.router)

    frontend_dist = (
        frontend_dist_override
        if frontend_dist_override is not None
        else Path(__file__).resolve().parents[2] / "frontend" / "dist"
    )
    if frontend_dist.exists():
        assets_dir = frontend_dist / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        index_file = (frontend_dist / "index.html").resolve()

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str):
            if full_path.startswith("api/") or (
                is_prod and full_path in ("docs", "redoc", "openapi.json")
            ):
                raise HTTPException(status_code=404, detail="Not found")
            safe_file = _resolve_safe_static_file(frontend_dist, full_path)
            if safe_file is not None:
                return FileResponse(str(safe_file))
            if index_file.is_file():
                return FileResponse(str(index_file))
            raise HTTPException(status_code=404, detail="Not found")

    return app


app = create_app()
