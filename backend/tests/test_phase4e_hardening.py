"""Phase 4E Final Release Hardening regression tests.

Covers:
- P0-3: Genuine Gemini SDK HTTP timeout (`http_options`) & overall retry deadline
- P0-2: Durable AuthStateStore (SQLite restart + FirestoreAuthStateStore unit test with fake client)
- P1-1: Session-based voice rate limiting under shared proxy/venue IP + global daily cap
- P1-2: Bounded LRU & TTL eviction for judge demo SQLite sessions
- P1-3: iOS Safari M4A audio MIME normalization (`audio/m4a`, `audio/x-m4a` -> `audio/mp4`)
- P2-1: `infra/setup.sh` syntax & fail-closed PROJECT_ID guards
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.repositories.sqlite_repo import SQLiteShopRepository
from app.schemas import ParsedOrderItem, ParsedVoiceCommand
from app.services.auth_service import (
    AuthService,
    FirestoreAuthStateStore,
    RateLimitExceededError,
)
from app.services.gemini_service import (
    GeminiInvocationError,
    GeminiVoiceParser,
    _run_with_transient_retry,
)


class _RecordingVoiceParser(GeminiVoiceParser):
    """Explicitly labeled test double that records normalized MIME types."""

    def __init__(self) -> None:
        super().__init__(api_key="test-double-only", model="gemini-test-double")
        self.received_mimes: list[str] = []

    def parse_audio(self, audio_bytes, mime_type, profile, inventory):
        self.received_mimes.append(mime_type)
        return (
            ParsedVoiceCommand(
                intent="create_order",
                transcript_te="రమేష్ షాపుకి 1 కిలో లమ్సా టీ పొడి",
                transcript_en="1 kg Lamsa Tea Powder for Ramesh Shop",
                customer_name="Ramesh Shop",
                order_type="retail",
                items=[
                    ParsedOrderItem(
                        sku="LAMSA_MIX_TEA",
                        item_name="Lamsa Mix Tea Powder",
                        quantity=1.0,
                        unit="kg",
                        pack_size_g=500,
                    )
                ],
                needs_clarification=False,
                confirmation_te="రమేష్ షాపుకి 1 కిలో లమ్సా మిక్స్ టీ పొడి నిర్ధారించాలా?",
                confirmation_en="Confirm 1 kg Lamsa Mix Tea Powder for Ramesh Shop?",
                confidence=0.95,
            ),
            12,
        )

    def parse_text(self, transcript_text, profile, inventory):
        return (
            ParsedVoiceCommand(
                intent="check_stock",
                transcript_te=transcript_text,
                transcript_en="Stock check",
                items=[],
                needs_clarification=False,
                confirmation_te="స్టాక్ తనిఖీ",
                confirmation_en="Stock check",
                confidence=0.95,
            ),
            10,
        )


# ---------------------------------------------------------------------------
# P0-3: Gemini SDK HTTP timeout & overall retry deadline
# ---------------------------------------------------------------------------


def test_gemini_client_passes_sdk_http_timeout_and_enforces_retry_deadline(monkeypatch) -> None:
    captured: dict[str, Any] = {}

    class _FakeGenAIClient:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)

    fake_genai_module = SimpleNamespace(Client=_FakeGenAIClient)
    fake_google_pkg = SimpleNamespace(genai=fake_genai_module)
    monkeypatch.setitem(sys.modules, "google", fake_google_pkg)
    monkeypatch.setitem(sys.modules, "google.genai", fake_genai_module)

    parser = GeminiVoiceParser(api_key="fake-key-for-unit-test", model="gemini-helium", timeout_seconds=15.0)
    parser._get_client()

    assert captured["api_key"] == "fake-key-for-unit-test"
    assert captured["http_options"] == {"timeout": 15000}

    # Verify retry loop respects overall deadline and stops instead of sleeping past it
    attempts = 0

    def _always_503() -> None:
        nonlocal attempts
        attempts += 1
        err = RuntimeError("503 Service Unavailable")
        err.status_code = 503  # type: ignore[attr-defined]
        raise err

    expired_deadline = time.monotonic() - 0.1
    with pytest.raises(TimeoutError):
        _run_with_transient_retry(_always_503, max_retries=2, deadline=expired_deadline)
    assert attempts == 0

    # Also verify a retryable 503 with a tiny remaining deadline does not retry past deadline
    short_deadline = time.monotonic() + 0.01

    def _slow_503() -> None:
        nonlocal attempts
        attempts += 1
        time.sleep(0.02)
        err = RuntimeError("503 Service Unavailable")
        err.status_code = 503  # type: ignore[attr-defined]
        raise err

    with pytest.raises(TimeoutError):
        _run_with_transient_retry(_slow_503, max_retries=2, deadline=short_deadline)
    assert attempts == 1


# ---------------------------------------------------------------------------
# P0-2: Durable AuthStateStore (Firestore unit test + SQLite restart)
# ---------------------------------------------------------------------------


class _FakeFirestoreSnap:
    def __init__(self, data: dict[str, Any] | None) -> None:
        self._data = data
        self.exists = data is not None

    def to_dict(self) -> dict[str, Any] | None:
        return dict(self._data) if self._data is not None else None


class _FakeFirestoreDocRef:
    def __init__(self, store: dict[str, dict[str, Any]], doc_id: str) -> None:
        self._store = store
        self._doc_id = doc_id

    def get(self, transaction: Any = None) -> _FakeFirestoreSnap:
        return _FakeFirestoreSnap(self._store.get(self._doc_id))

    def set(self, data: dict[str, Any]) -> None:
        self._store[self._doc_id] = dict(data)

    def delete(self) -> None:
        self._store.pop(self._doc_id, None)


class _FakeFirestoreCollection:
    def __init__(self, store: dict[str, dict[str, Any]]) -> None:
        self._store = store

    def document(self, doc_id: str) -> _FakeFirestoreDocRef:
        return _FakeFirestoreDocRef(self._store, doc_id)


class _FakeFirestoreClient:
    """In-memory fake Firestore client for unit testing ONLY (NOT emulator/live Firestore evidence)."""

    def __init__(self) -> None:
        self.collections: dict[str, dict[str, dict[str, Any]]] = {}

    def collection(self, name: str) -> _FakeFirestoreCollection:
        return _FakeFirestoreCollection(self.collections.setdefault(name, {}))


def test_firestore_auth_state_store_durability_unit() -> None:
    fake_client = _FakeFirestoreClient()
    settings = Settings(
        app_env="development",
        storage_backend="firestore",
        session_signing_key="a" * 40,
        rate_limit_max_attempts=2,
        rate_limit_global_max_attempts=5,
        voice_daily_limit=2,
    )

    store_instance_1 = FirestoreAuthStateStore(client=fake_client)
    auth1 = AuthService(settings=settings, store=store_instance_1)
    auth1.setup_owner_pin("246810")

    token, session = auth1.create_session_token("owner")
    assert auth1.verify_session_token(token) is not None

    # Revoke session and consume daily voice cap on instance 1
    auth1.revoke_session(session)
    auth1.check_voice_rate_limit(session_id="s1", client_key="2001:db8::1/64")
    auth1.check_voice_rate_limit(session_id="s2", client_key="2001:db8::1/64")

    # Simulate container restart / second Cloud Run instance sharing Firestore
    store_instance_2 = FirestoreAuthStateStore(client=fake_client)
    auth2 = AuthService(settings=settings, store=store_instance_2)

    assert auth2.is_pin_configured() is True
    assert auth2.verify_session_token(token) is None  # Revocation survived restart
    with pytest.raises(RateLimitExceededError):
        auth2.check_voice_rate_limit(session_id="s3", client_key="2001:db8::2")

    # Verify IPv6/slash key rate-limiting works safely without invalid Firestore doc IDs
    assert auth2.authenticate_owner_pin("000000", "2001:db8::/64") is False
    assert auth2.authenticate_owner_pin("000000", "2001:db8::/64") is False
    with pytest.raises(RateLimitExceededError):
        auth2.authenticate_owner_pin("246810", "2001:db8::/64")


def test_sqlite_auth_state_persists_across_restart(tmp_path: Path) -> None:
    db_path = str(tmp_path / "auth_restart.db")
    settings = Settings(app_env="development", session_signing_key="b" * 40, voice_daily_limit=1)

    auth1 = AuthService(settings=settings, auth_db_path=db_path)
    token, session = auth1.create_session_token("demo")
    auth1.revoke_session(session)
    auth1.check_voice_rate_limit(session_id=session.session_id, client_key="10.0.0.1")

    auth2 = AuthService(settings=settings, auth_db_path=db_path)
    assert auth2.verify_session_token(token) is None
    with pytest.raises(RateLimitExceededError):
        auth2.check_voice_rate_limit(session_id="fresh-session", client_key="10.0.0.2")


# ---------------------------------------------------------------------------
# P1-1: Session-based voice rate limiting under shared proxy IP
# ---------------------------------------------------------------------------


def test_shared_proxy_ip_sessions_do_not_starve_each_other_while_global_cap_holds(tmp_path: Path) -> None:
    settings = Settings(
        app_env="development",
        sqlite_db_path=str(tmp_path / "shop.db"),
        demo_sessions_dir=str(tmp_path / "demo_sessions"),
        voice_rate_limit_per_minute=2,
        voice_client_rate_limit_per_minute=10,
        voice_daily_limit=3,
    )
    app = create_app(
        settings=settings,
        repo=SQLiteShopRepository(str(tmp_path / "shop.db")),
        voice_parser=_RecordingVoiceParser(),
    )

    client_a = TestClient(app)
    client_b = TestClient(app)

    csrf_a = client_a.post("/api/auth/demo-login").json()["csrf_token"]
    csrf_b = client_b.post("/api/auth/demo-login").json()["csrf_token"]

    # Session A hits its per-session limit of 2/min
    assert client_a.post("/api/voice/parse-text", json={"text": "స్టాక్"}, headers={"X-CSRF-Token": csrf_a}).status_code == 200
    assert client_a.post("/api/voice/parse-text", json={"text": "స్టాక్"}, headers={"X-CSRF-Token": csrf_a}).status_code == 200
    assert client_a.post("/api/voice/parse-text", json={"text": "స్టాక్"}, headers={"X-CSRF-Token": csrf_a}).status_code == 429

    # Session B on the exact same IP (testclient) is NOT starved by Session A
    assert client_b.post("/api/voice/parse-text", json={"text": "స్టాక్"}, headers={"X-CSRF-Token": csrf_b}).status_code == 200

    # Global daily cap (3) now blocks further calls from Session B too
    assert client_b.post("/api/voice/parse-text", json={"text": "స్టాక్"}, headers={"X-CSRF-Token": csrf_b}).status_code == 429


# ---------------------------------------------------------------------------
# P1-2: Bounded LRU & TTL eviction for judge demo sessions
# ---------------------------------------------------------------------------


def test_bounded_lru_demo_sessions_evict_oldest_and_prune_expired_files(tmp_path: Path) -> None:
    demo_dir = tmp_path / "demo_sessions"
    settings = Settings(
        app_env="development",
        sqlite_db_path=str(tmp_path / "shop.db"),
        demo_sessions_dir=str(demo_dir),
        max_demo_sessions=2,
        demo_session_ttl_seconds=3600,
    )
    app = create_app(
        settings=settings,
        repo=SQLiteShopRepository(str(tmp_path / "shop.db")),
        voice_parser=_RecordingVoiceParser(),
    )

    clients = [TestClient(app) for _ in range(3)]
    for c in clients:
        assert c.post("/api/auth/demo-login").status_code == 200
        assert c.get("/api/inventory").status_code == 200

    # LRU cache must stay bounded at max_demo_sessions=2
    assert len(app.state.demo_repos) == 2
    # Disk files for evicted session must also be cleaned up
    remaining_dbs = list(demo_dir.glob("demo_*.db"))
    assert len(remaining_dbs) == 2

    # Simulate TTL expiration on one remaining session and trigger pruning via a 4th session
    first_key = next(iter(app.state.demo_repo_last_used.keys()))
    app.state.demo_repo_last_used[first_key] = time.time() - 7200

    client_4 = TestClient(app)
    assert client_4.post("/api/auth/demo-login").status_code == 200
    assert client_4.get("/api/inventory").status_code == 200
    assert first_key not in app.state.demo_repos
    assert not (demo_dir / f"demo_{first_key}.db").exists()


# ---------------------------------------------------------------------------
# P1-3: M4A audio MIME normalization for iOS Safari
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("raw_mime", ["audio/m4a", "audio/x-m4a", "audio/x-m4a; codecs=mp4a.40.2"])
def test_m4a_audio_mime_types_normalized_to_mp4(tmp_path: Path, raw_mime: str) -> None:
    parser = _RecordingVoiceParser()
    settings = Settings(
        app_env="development",
        sqlite_db_path=str(tmp_path / "shop.db"),
        demo_sessions_dir=str(tmp_path / "demo_sessions"),
    )
    app = create_app(
        settings=settings,
        repo=SQLiteShopRepository(str(tmp_path / "shop.db")),
        voice_parser=parser,
    )
    client = TestClient(app)
    csrf = client.post("/api/auth/demo-login").json()["csrf_token"]

    res = client.post(
        "/api/voice/parse-audio",
        files={"audio": ("clip.m4a", b"fake-m4a-bytes", raw_mime)},
        headers={"X-CSRF-Token": csrf},
    )
    assert res.status_code == 200
    assert parser.received_mimes == ["audio/mp4"]


# ---------------------------------------------------------------------------
# P2-1: infra/setup.sh syntax and fail-closed PROJECT_ID guards
# ---------------------------------------------------------------------------


def test_infra_setup_sh_syntax_and_fail_closed_guards() -> None:
    script = Path(__file__).resolve().parents[2] / "infra" / "setup.sh"
    assert script.is_file()

    # 1. Valid bash syntax
    syntax = subprocess.run(["bash", "-n", str(script)], capture_output=True, text=True)
    assert syntax.returncode == 0, syntax.stderr

    # 2. Fails closed when PROJECT_ID is unset
    env_no_proj = {k: v for k, v in os.environ.items() if k != "PROJECT_ID"}
    res_unset = subprocess.run(["bash", str(script)], env=env_no_proj, capture_output=True, text=True)
    assert res_unset.returncode != 0
    assert "PROJECT_ID is required" in res_unset.stderr

    # 3. Fails closed when PROJECT_ID is personal default static-lens-301711
    env_personal = dict(env_no_proj, PROJECT_ID="static-lens-301711")
    res_personal = subprocess.run(["bash", str(script)], env=env_personal, capture_output=True, text=True)
    assert res_personal.returncode != 0
    assert "static-lens-301711" in res_personal.stderr


# ---------------------------------------------------------------------------
# Phase 4G: Flat inline schema, interactions.create timeout=, & prompt 504
# ---------------------------------------------------------------------------


def test_flat_schema_and_interactions_timeout_and_prompt_504(tmp_path: Path) -> None:
    import json
    from app.services.gemini_service import PARSED_VOICE_COMMAND_SCHEMA

    schema_str = json.dumps(PARSED_VOICE_COMMAND_SCHEMA)
    assert "$defs" not in schema_str
    assert "$ref" not in schema_str
    assert "anyOf" not in schema_str

    # Verify parse_text passes explicit timeout= directly to client.interactions.create
    seen_kwargs: dict[str, Any] = {}

    class _FakeInteractions:
        def create(self, **kwargs: Any) -> Any:
            seen_kwargs.update(kwargs)
            return SimpleNamespace(
                output_text=json.dumps(
                    {
                        "intent": "check_stock",
                        "order_type": "retail",
                        "customer_name": None,
                        "items": [],
                        "target_status": None,
                        "notes": None,
                        "transcript_te": "స్టాక్",
                        "transcript_en": "stock",
                        "confirmation_te": "స్టాక్ తనిఖీ",
                        "confirmation_en": "Stock check",
                        "confidence": 0.9,
                        "needs_clarification": False,
                        "clarification_question_te": None,
                    }
                )
            )

    repo = SQLiteShopRepository(str(tmp_path / "shop_4g.db"))
    repo.seed_if_empty(seed_demo_orders=False)
    parser = GeminiVoiceParser(
        api_key="test-double",
        model="gemini-helium",
        client=SimpleNamespace(interactions=_FakeInteractions()),
        timeout_seconds=12.0,
    )
    parsed, _ = parser.parse_text("స్టాక్", repo.get_business_profile(), repo.list_inventory())
    assert parsed.intent == "check_stock"
    assert "timeout" in seen_kwargs and 0 < seen_kwargs["timeout"] <= 12.0
    assert seen_kwargs["response_format"]["schema"] is PARSED_VOICE_COMMAND_SCHEMA

    # Verify stalled worker returns HTTP 504 promptly (abandon_on_cancel=True)
    class _StalledParser(GeminiVoiceParser):
        def __init__(self) -> None:
            super().__init__(api_key="test-double", model="gemini-test-double", timeout_seconds=0.15)

        def parse_text(self, text, profile, inventory):
            time.sleep(2.0)
            raise AssertionError("Should have been abandoned before completion")

    settings = Settings(
        app_env="development",
        sqlite_db_path=str(tmp_path / "shop_504.db"),
        demo_sessions_dir=str(tmp_path / "demo_504"),
        gemini_timeout_seconds=0.15,
    )
    app = create_app(
        settings=settings,
        repo=SQLiteShopRepository(str(tmp_path / "shop_504.db")),
        voice_parser=_StalledParser(),
    )
    client = TestClient(app)
    csrf = client.post("/api/auth/demo-login").json()["csrf_token"]
    t0 = time.perf_counter()
    res = client.post(
        "/api/voice/parse-text",
        json={"text": "స్టాక్"},
        headers={"X-CSRF-Token": csrf},
    )
    elapsed = time.perf_counter() - t0
    assert res.status_code == 504
    assert elapsed < 1.2, f"Expected prompt 504 via abandon_on_cancel=True, took {elapsed:.2f}s"


def test_generate_content_primary_path_for_text_and_audio(tmp_path: Path) -> None:
    import json
    from app.services.gemini_service import PARSED_VOICE_COMMAND_SCHEMA

    calls: list[dict[str, Any]] = []

    class _FakeModels:
        def generate_content(self, **kwargs: Any) -> Any:
            calls.append(kwargs)
            return SimpleNamespace(
                text=json.dumps(
                    {
                        "intent": "create_order",
                        "order_type": "retail",
                        "customer_name": "రమేష్",
                        "items": [
                            {
                                "sku": "LAMSA_MIX_TEA",
                                "item_name": "Lamsa Mix Tea Powder",
                                "quantity": 2.0,
                                "unit": "kg",
                                "pack_size_g": 500,
                                "is_bulk": False,
                            }
                        ],
                        "target_status": "pending",
                        "notes": None,
                        "transcript_te": "రమేష్ షాపుకి రెండు కిలోల లమ్సా టీ పొడి, అర కిలో ప్యాకెట్లలో ఇవ్వాలి.",
                        "transcript_en": "2 kg Lamsa tea powder in 500g packets for Ramesh Shop",
                        "confirmation_te": "రమేష్ గారికి 2 కేజీ లమ్సా మిక్స్ టీ పొడి నిర్ధారించాలా?",
                        "confirmation_en": "Confirm 2 kg Lamsa Mix Tea Powder for Ramesh?",
                        "confidence": 1.0,
                        "needs_clarification": False,
                        "clarification_question_te": None,
                    }
                )
            )

    repo = SQLiteShopRepository(str(tmp_path / "shop_gc.db"))
    repo.seed_if_empty(seed_demo_orders=False)
    parser = GeminiVoiceParser(
        api_key="test-double",
        model="gemini-3.5-flash-lite",
        client=SimpleNamespace(models=_FakeModels()),
        timeout_seconds=15.0,
    )
    parsed_text, _ = parser.parse_text(
        "రమేష్ షాపుకి రెండు కిలోల లమ్సా టీ పొడి",
        repo.get_business_profile(),
        repo.list_inventory(),
    )
    parsed_audio, _ = parser.parse_audio(
        b"fake-audio-bytes",
        "audio/mp4",
        repo.get_business_profile(),
        repo.list_inventory(),
    )
    assert len(calls) == 2
    assert calls[0]["model"] == "gemini-3.5-flash-lite"
    assert calls[0]["config"].response_mime_type == "application/json"
    assert calls[0]["config"].response_json_schema == PARSED_VOICE_COMMAND_SCHEMA
    assert parsed_text.items[0].sku == "LAMSA_MIX_TEA"
    assert parsed_audio.items[0].pack_size_g == 500


