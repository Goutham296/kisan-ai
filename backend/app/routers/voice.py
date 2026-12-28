from __future__ import annotations

import logging
import anyio
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile

logger = logging.getLogger(__name__)

from app.config import Settings
from app.dependencies import (
    get_auth_service,
    get_repo,
    get_settings_dep,
    get_shop_service,
    get_voice_parser,
    require_csrf,
)
from app.repositories.base import ShopRepository
from app.schemas import TextParseRequest, VoiceParseResponse
from app.services.auth_service import AuthService, RateLimitExceededError, SessionInfo
from app.services.gemini_service import (
    GeminiInvocationError,
    GeminiNotConfiguredError,
    GeminiVoiceParser,
)
from app.services.shop_service import ShopService

router = APIRouter(prefix="/api/voice", tags=["voice"])

ALLOWED_AUDIO_MIME_PREFIXES = (
    "audio/webm",
    "audio/ogg",
    "audio/wav",
    "audio/x-wav",
    "audio/mp3",
    "audio/mpeg",
    "audio/mp4",
    "audio/m4a",
    "audio/x-m4a",
    "audio/aac",
    "audio/flac",
)


def _normalize_mime_type(raw_mime: str | None) -> str:
    if not raw_mime:
        return "audio/webm"
    base = raw_mime.split(";")[0].strip().lower()
    if base == "audio/x-wav":
        return "audio/wav"
    if base in ("audio/m4a", "audio/x-m4a"):
        return "audio/mp4"
    return base


def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def _read_bounded_upload(upload: UploadFile, max_bytes: int) -> bytes:
    """Read upload in chunks so oversized payloads fail 413 before buffering into memory."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Audio clip exceeds {max(1, max_bytes // (1024 * 1024))} MB limit.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


@router.post("/parse-audio", response_model=VoiceParseResponse)
async def parse_audio_command(
    request: Request,
    audio: UploadFile = File(...),
    session: SessionInfo = Depends(require_csrf),
    auth: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings_dep),
    repo: ShopRepository = Depends(get_repo),
    shop_service: ShopService = Depends(get_shop_service),
    parser: GeminiVoiceParser = Depends(get_voice_parser),
) -> VoiceParseResponse:
    mime_type = _normalize_mime_type(audio.content_type)
    if not any(mime_type.startswith(prefix) for prefix in ALLOWED_AUDIO_MIME_PREFIXES):
        raise HTTPException(
            status_code=400,
            detail="Unsupported audio format. Use WebM, OGG, WAV, MP3, or MP4 audio.",
        )

    audio_bytes = await _read_bounded_upload(audio, settings.max_audio_bytes)
    if not audio_bytes:
        raise HTTPException(status_code=400, detail="Uploaded audio clip is empty.")

    try:
        auth.check_voice_rate_limit(session.session_id, _client_key(request))
    except RateLimitExceededError as exc:
        raise HTTPException(
            status_code=429,
            detail="Voice request limit reached. Please wait a moment or use manual entry.",
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc

    profile = repo.get_business_profile()
    inventory = repo.list_inventory(include_inactive=False)
    try:
        with anyio.fail_after(settings.gemini_timeout_seconds):
            parsed, latency_ms = await anyio.to_thread.run_sync(
                parser.parse_audio,
                audio_bytes,
                mime_type,
                profile,
                inventory,
                abandon_on_cancel=True,
            )
    except GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except TimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail="Voice AI timed out. Please try again or use manual order entry.",
        ) from exc
    except GeminiInvocationError as exc:
        logger.warning("Gemini invocation error: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="Voice AI could not process the request. Please try again or use manual entry.",
        ) from exc

    return shop_service.enrich_proposal(parsed, latency_ms, parser.model)


@router.post("/parse-text", response_model=VoiceParseResponse)
async def parse_text_command(
    request: Request,
    payload: TextParseRequest,
    session: SessionInfo = Depends(require_csrf),
    auth: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings_dep),
    repo: ShopRepository = Depends(get_repo),
    shop_service: ShopService = Depends(get_shop_service),
    parser: GeminiVoiceParser = Depends(get_voice_parser),
) -> VoiceParseResponse:
    try:
        auth.check_voice_rate_limit(session.session_id, _client_key(request))
    except RateLimitExceededError as exc:
        raise HTTPException(
            status_code=429,
            detail="Voice request limit reached. Please wait a moment or use manual entry.",
            headers={"Retry-After": str(exc.retry_after_seconds)},
        ) from exc

    profile = repo.get_business_profile()
    inventory = repo.list_inventory(include_inactive=False)
    try:
        with anyio.fail_after(settings.gemini_timeout_seconds):
            parsed, latency_ms = await anyio.to_thread.run_sync(
                parser.parse_text,
                payload.text.strip(),
                profile,
                inventory,
                abandon_on_cancel=True,
            )
    except GeminiNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except TimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail="Voice AI timed out. Please try again or use manual order entry.",
        ) from exc
    except GeminiInvocationError as exc:
        logger.warning("Gemini invocation error: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="Voice AI could not process the request. Please try again or use manual entry.",
        ) from exc

    return shop_service.enrich_proposal(parsed, latency_ms, parser.model)
