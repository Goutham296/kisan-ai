"""Phase 4 Security, Concurrency, Session Expiry, Per-Judge Demo Isolation,
and Error-Handling Automated Tests.

NOTE: Any Gemini test double used here is explicitly labeled TEST DOUBLE ONLY
and never represents a live Gemini API evaluation.
"""

from __future__ import annotations

import concurrent.futures
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.repositories.sqlite_repo import SQLiteShopRepository
from app.services.auth_service import AuthService, hash_pin
from app.services.gemini_service import GeminiVoiceParser


class TestDoubleTimeoutClient:
    """TEST DOUBLE ONLY: simulates a Gemini API timeout."""

    __test__ = False

    class _Interactions:
        def create(self, **kwargs: Any) -> Any:
            raise TimeoutError("Simulated upstream Gemini timeout")

    def __init__(self) -> None:
        self.interactions = self._Interactions()


def _make_app(tmp_path: Path, **overrides: Any):
    db_file = str(tmp_path / "sec_kisan.db")
    demo_dir = str(tmp_path / "demo_sessions")
    settings = Settings(
        gemini_api_key=overrides.pop("gemini_api_key", ""),
        gemini_model="gemini-helium",
        storage_backend="sqlite",
        sqlite_db_path=db_file,
        demo_sessions_dir=demo_dir,
        cookie_secure=False,
        **overrides,
    )
    repo = SQLiteShopRepository(db_path=db_file)
    auth_service = AuthService(settings=settings, auth_db_path=db_file)
    parser = GeminiVoiceParser(
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
        client=overrides.get("client_double"),
    )
    app = create_app(
        settings=settings,
        repo=repo,
        voice_parser=parser,
        auth_service=auth_service,
    )
    return app, auth_service


def test_public_first_time_pin_setup_blocked_in_production(tmp_path: Path) -> None:
    app, _ = _make_app(
        tmp_path,
        app_env="production",
        owner_pin_hash=hash_pin("246810"),
        session_signing_key="s" * 40,
    )
    client = TestClient(app)

    res = client.post("/api/auth/setup-pin", json={"pin": "112233"})
    assert res.status_code == 403
    assert "disabled in production" in res.json()["detail"].lower()


def test_session_expiry_rejects_expired_cookie(tmp_path: Path) -> None:
    app, auth = _make_app(tmp_path, owner_pin_hash=hash_pin("246810"))
    expired_token, session = auth.create_session_token("owner", ttl_override=-10)
    assert auth.verify_session_token(expired_token) is None

    client = TestClient(app)
    client.cookies.set("kisan_session", expired_token)
    client.cookies.set("kisan_csrf", session.csrf_token)
    res = client.get("/api/inventory")
    assert res.status_code == 401


def test_xff_header_spoofing_cannot_bypass_global_pin_rate_limit(tmp_path: Path) -> None:
    app, _ = _make_app(
        tmp_path,
        owner_pin_hash=hash_pin("246810"),
        rate_limit_max_attempts=5,
        rate_limit_global_max_attempts=6,
    )
    client = TestClient(app)

    # Spoof a different X-Forwarded-For IP on every attempt
    for i in range(5):
        res = client.post(
            "/api/auth/login",
            json={"pin": f"00000{i}"},
            headers={"X-Forwarded-For": f"203.0.113.{i + 1}"},
        )
        assert res.status_code == 401

    locked = client.post(
        "/api/auth/login",
        json={"pin": "246810"},
        headers={"X-Forwarded-For": "198.51.100.99"},
    )
    assert locked.status_code == 429


def test_per_judge_demo_isolation_prevents_cross_judge_contamination(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path, owner_pin_hash=hash_pin("246810"))
    judge_a = TestClient(app)
    judge_b = TestClient(app)

    a_login = judge_a.post("/api/auth/demo-login")
    b_login = judge_b.post("/api/auth/demo-login")
    assert a_login.status_code == 200
    assert b_login.status_code == 200

    a_headers = {"X-CSRF-Token": a_login.json()["csrf_token"]}
    # Judge A places a 10 kg Lamsa Mix order in their demo session
    res_a = judge_a.post(
        "/api/orders/confirm",
        json={
            "customer_name": "Judge A Only Buyer",
            "order_type": "wholesale",
            "items": [
                {
                    "sku": "LAMSA_MIX_TEA",
                    "item_name": "Lamsa Mix Tea Powder",
                    "quantity": 10.0,
                    "unit": "kg",
                    "is_bulk": True,
                }
            ],
            "source": "manual",
        },
        headers=a_headers,
    )
    assert res_a.status_code == 201

    # Judge B must still see untouched demo stock (20.0 kg) and must NOT see Judge A's order
    b_inv = {i["sku"]: i["stock_qty"] for i in judge_b.get("/api/inventory").json()}
    assert b_inv["LAMSA_MIX_TEA"] == 20.0
    b_customers = {o["customer_name"] for o in judge_b.get("/api/orders").json()}
    assert "Judge A Only Buyer" not in b_customers


def test_concurrent_orders_never_allow_negative_inventory(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path, owner_pin_hash=hash_pin("246810"))
    client = TestClient(app)
    login = client.post("/api/auth/login", json={"pin": "246810"})
    headers = {"X-CSRF-Token": login.json()["csrf_token"]}

    # Biscuit Tea starts at 10.0 kg. Fire 5 concurrent 4.0 kg orders -> at most 2 can succeed (8 kg), never negative!
    def place(idx: int) -> int:
        res = client.post(
            "/api/orders/confirm",
            json={
                "customer_name": f"Concurrent Buyer {idx}",
                "order_type": "retail",
                "items": [
                    {
                        "sku": "BISCUIT_TEA",
                        "item_name": "Biscuit Flavour Tea Powder",
                        "quantity": 4.0,
                        "unit": "kg",
                        "pack_size_g": 1000,
                        "is_bulk": False,
                    }
                ],
                "source": "manual",
                "client_request_id": f"conc-{idx}",
            },
            headers=headers,
        )
        return res.status_code

    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        statuses = list(pool.map(place, range(5)))

    assert statuses.count(201) == 2
    assert statuses.count(409) == 3

    inv = {i["sku"]: i["stock_qty"] for i in client.get("/api/inventory").json()}
    assert inv["BISCUIT_TEA"] == 2.0


def test_audio_upload_limits_bad_mime_and_gemini_timeout_504(tmp_path: Path) -> None:
    db_file = str(tmp_path / "timeout_kisan.db")
    settings = Settings(
        gemini_api_key="test-key-not-live",
        gemini_model="gemini-helium",
        storage_backend="sqlite",
        sqlite_db_path=db_file,
        demo_sessions_dir=str(tmp_path / "demo"),
        owner_pin_hash=hash_pin("246810"),
        max_audio_bytes=1024,
        voice_rate_limit_per_minute=1,
    )
    repo = SQLiteShopRepository(db_path=db_file)
    auth = AuthService(settings=settings, auth_db_path=db_file)
    parser = GeminiVoiceParser(api_key="test-key-not-live", model="gemini-helium", client=TestDoubleTimeoutClient())
    app = create_app(settings=settings, repo=repo, voice_parser=parser, auth_service=auth)

    client = TestClient(app)
    login = client.post("/api/auth/login", json={"pin": "246810"})
    headers = {"X-CSRF-Token": login.json()["csrf_token"]}

    # Security headers present
    health = client.get("/api/health")
    assert health.headers.get("X-Content-Type-Options") == "nosniff"
    assert health.headers.get("X-Frame-Options") == "DENY"

    # Bad MIME rejected with 400
    bad_mime = client.post(
        "/api/voice/parse-audio",
        files={"audio": ("doc.pdf", b"%PDF-1.4", "application/pdf")},
        headers=headers,
    )
    assert bad_mime.status_code == 400

    # Oversized audio rejected with 413
    too_big = client.post(
        "/api/voice/parse-audio",
        files={"audio": ("big.webm", b"x" * 2048, "audio/webm")},
        headers=headers,
    )
    assert too_big.status_code == 413

    # Upstream Gemini timeout returns clean 504
    timed_out = client.post(
        "/api/voice/parse-text",
        json={"text": "2 kg Lamsa tea"},
        headers=headers,
    )
    assert timed_out.status_code == 504

    # 4th voice request within 1 minute hits per-session cost-abuse rate limit (429)
    rate_limited = client.post(
        "/api/voice/parse-text",
        json={"text": "2 kg Lamsa tea"},
        headers=headers,
    )
    assert rate_limited.status_code == 429


def test_invalid_quantities_and_green_tea_fractional_packets_rejected(tmp_path: Path) -> None:
    app, _ = _make_app(tmp_path, owner_pin_hash=hash_pin("246810"))
    client = TestClient(app)
    login = client.post("/api/auth/login", json={"pin": "246810"})
    headers = {"X-CSRF-Token": login.json()["csrf_token"]}

    # Negative/zero quantity rejected by Pydantic (422)
    zero_qty = client.post(
        "/api/orders/confirm",
        json={
            "customer_name": "Bad Qty Buyer",
            "order_type": "retail",
            "items": [{"sku": "LAMSA_MIX_TEA", "item_name": "Lamsa Mix Tea Powder", "quantity": 0, "unit": "kg"}],
            "source": "manual",
        },
        headers=headers,
    )
    assert zero_qty.status_code == 422

    # Fractional Green Tea Packets (e.g. 2.5 packets) rejected (422)
    frac_green = client.post(
        "/api/orders/confirm",
        json={
            "customer_name": "Fractional Buyer",
            "order_type": "retail",
            "items": [{"sku": "GREEN_TEA_PACKETS", "item_name": "Green Tea Packets", "quantity": 2.5, "unit": "packet"}],
            "source": "manual",
        },
        headers=headers,
    )
    assert frac_green.status_code == 422
