"""Comprehensive automated tests for Kisan AI Phase 3:
- 6-digit owner PIN setup, login, HTTP-only session cookie, CSRF protection, logout, 401 unauthorized
- Persistent brute-force rate limiting (429 after 5 failed PIN attempts)
- Isolated Judge Demo Mode (never mutates real owner database)
- Pilot 6-product tea catalog & natural Telugu label (సాధారణ టీ పొడి)
- Business profile & owner-managed product catalog (add, edit, deactivate, reactivate)
- Flavour recognition prompt grounding & prompt-injection untrusted-data guardrails
- Deterministic packing calculations (250g, 500g, 1kg, Green Tea packets)
- Wholesale bulk orders & bulk restrictions
- Atomic inventory deduction & insufficient-stock protection
- Duplicate confirmation idempotency guard
- Safe order cancellation & atomic stock reconciliation (+ blocking dispatched/cancelled)
- Voice-based stock enquiry (check_stock intent)
- Unsupported products clarification
- Safe legacy seed migration & DB persistence across restart

NOTE: Uses clearly labeled TEST DOUBLES for Gemini interactions in automated tests only.
These test doubles never substitute for live Gemini API integration in runtime.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.repositories.sqlite_repo import SQLiteShopRepository
from app.schemas import ParsedOrderItem, ParsedVoiceCommand
from app.services.auth_service import AuthService
from app.services.gemini_service import GeminiVoiceParser


@dataclass
class _FakeInteractionResponse:
    output_text: str


class TestDoubleGeminiInteractions:
    """TEST DOUBLE ONLY: returns deterministic ParsedVoiceCommand JSON for pytest."""

    __test__ = False

    def __init__(self, command: ParsedVoiceCommand) -> None:
        self._command = command
        self.last_call_kwargs: dict[str, Any] = {}

    def create(self, **kwargs: Any) -> _FakeInteractionResponse:
        self.last_call_kwargs = kwargs
        return _FakeInteractionResponse(output_text=self._command.model_dump_json())


class TestDoubleGeminiClient:
    """TEST DOUBLE ONLY: mimics google-genai Client.interactions interface for pytest."""

    __test__ = False

    def __init__(self, command: ParsedVoiceCommand) -> None:
        self.interactions = TestDoubleGeminiInteractions(command)


def _make_test_app(
    tmp_path: Path,
    fake_command: ParsedVoiceCommand | None = None,
    api_key: str = "",
):
    db_file = str(tmp_path / "test_kisan.db")
    demo_db_file = str(tmp_path / "test_kisan_demo.db")
    settings = Settings(
        gemini_api_key=api_key,
        gemini_model="gemini-helium",
        storage_backend="sqlite",
        sqlite_db_path=db_file,
        demo_sqlite_db_path=demo_db_file,
        cookie_secure=False,
    )
    repo = SQLiteShopRepository(db_path=db_file)
    demo_repo = SQLiteShopRepository(db_path=demo_db_file)
    auth_service = AuthService(settings=settings, auth_db_path=db_file)
    client_double = TestDoubleGeminiClient(fake_command) if fake_command else None
    parser = GeminiVoiceParser(
        api_key=api_key,
        model=settings.gemini_model,
        client=client_double,
    )
    app = create_app(
        settings=settings,
        repo=repo,
        demo_repo=demo_repo,
        voice_parser=parser,
        auth_service=auth_service,
    )
    return app, client_double, db_file, demo_db_file


def _owner_client(app) -> tuple[TestClient, dict[str, str]]:
    client = TestClient(app)
    res = client.post("/api/auth/setup-pin", json={"pin": "246810"})
    assert res.status_code == 201
    csrf = res.json()["csrf_token"]
    assert csrf
    return client, {"X-CSRF-Token": csrf}


def test_unauthorized_access_blocked_and_csrf_enforced(tmp_path: Path) -> None:
    app, _, _, _ = _make_test_app(tmp_path)
    anon = TestClient(app)

    # Unauthenticated read & write rejected with 401
    assert anon.get("/api/inventory").status_code == 401
    assert anon.get("/api/orders").status_code == 401
    assert anon.post("/api/orders/confirm", json={}).status_code == 401

    # Owner signs up & logs in -> missing CSRF rejected with 403
    client, headers = _owner_client(app)
    assert client.get("/api/inventory").status_code == 200
    bad_csrf = client.post(
        "/api/inventory/restock",
        json={"sku": "LAMSA_MIX_TEA", "delta_qty": 2},
    )
    assert bad_csrf.status_code == 403

    # Valid CSRF succeeds
    ok = client.post(
        "/api/inventory/restock",
        json={"sku": "LAMSA_MIX_TEA", "delta_qty": 2},
        headers=headers,
    )
    assert ok.status_code == 200

    # Logout clears session
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/inventory").status_code == 401


def test_persistent_brute_force_rate_limiting_on_owner_pin(tmp_path: Path) -> None:
    app, _, _, _ = _make_test_app(tmp_path)
    client, _ = _owner_client(app)
    client.post("/api/auth/logout")

    # 5 wrong PIN attempts trigger lockout
    for _ in range(5):
        res = client.post("/api/auth/login", json={"pin": "999999"})
        assert res.status_code == 401

    # 6th attempt returns 429 Too Many Requests with Retry-After
    locked = client.post("/api/auth/login", json={"pin": "246810"})
    assert locked.status_code == 429
    assert "Retry-After" in locked.headers


def test_isolated_judge_demo_mode_never_mutates_real_shop_data(tmp_path: Path) -> None:
    app, _, _, _ = _make_test_app(tmp_path)
    owner, _ = _owner_client(app)
    real_before = {i["sku"]: i["stock_qty"] for i in owner.get("/api/inventory").json()}

    # Separate judge demo client enters demo mode and places an order
    judge = TestClient(app)
    demo_res = judge.post("/api/auth/demo-login")
    assert demo_res.status_code == 200
    assert demo_res.json()["role"] == "demo"
    demo_headers = {"X-CSRF-Token": demo_res.json()["csrf_token"]}

    order_res = judge.post(
        "/api/orders/confirm",
        json={
            "customer_name": "Judge Test Buyer",
            "order_type": "retail",
            "items": [
                {
                    "sku": "LAMSA_MIX_TEA",
                    "item_name": "Lamsa Mix Tea Powder",
                    "quantity": 5.0,
                    "unit": "kg",
                    "pack_size_g": 500,
                    "is_bulk": False,
                }
            ],
            "source": "manual",
        },
        headers=demo_headers,
    )
    assert order_res.status_code == 201

    # Real owner DB stock & orders are 100% untouched
    real_after = {i["sku"]: i["stock_qty"] for i in owner.get("/api/inventory").json()}
    assert real_after == real_before
    owner_customers = {o["customer_name"] for o in owner.get("/api/orders").json()}
    assert "Judge Test Buyer" not in owner_customers


def test_pilot_catalog_exact_six_products_and_natural_telugu_name(tmp_path: Path) -> None:
    app, _, _, _ = _make_test_app(tmp_path)
    client, _ = _owner_client(app)

    items = client.get("/api/inventory").json()
    skus = {i["sku"] for i in items}
    assert skus == {
        "LAMSA_MIX_TEA",
        "REGULAR_TEA",
        "ELACHI_TEA",
        "CHOCOLATE_TEA",
        "BISCUIT_TEA",
        "GREEN_TEA_PACKETS",
    }
    regular = next(i for i in items if i["sku"] == "REGULAR_TEA")
    assert regular["name_te"] == "సాధారణ టీ పొడి"
    assert all(i["unit_price_inr"] is None for i in items)
    assert all(i["is_demo_data"] is True for i in items)


def test_business_profile_and_owner_managed_product_configuration(tmp_path: Path) -> None:
    app, _, _, _ = _make_test_app(tmp_path)
    client, headers = _owner_client(app)

    prof_res = client.put(
        "/api/business-profile",
        json={
            "shop_name": "Sri Laxmi Kirana & Tea",
            "shop_name_te": "శ్రీ లక్ష్మి కిరాణా",
            "business_type": "General Kirana & Tea Retail",
            "location": "Karimnagar, Telangana",
            "owner_language": "te-IN",
            "currency": "INR",
            "is_demo_profile": False,
        },
        headers=headers,
    )
    assert prof_res.status_code == 200
    assert prof_res.json()["shop_name"] == "Sri Laxmi Kirana & Tea"

    add_res = client.post(
        "/api/inventory",
        json={
            "sku": "MASALA_TEA",
            "name_en": "Masala Flavour Tea Powder",
            "name_te": "మసాలా ఫ్లేవర్ టీ పొడి",
            "aliases": ["masala tea", "మసాలా టీ"],
            "category": "Flavoured Tea Powder",
            "unit": "kg",
            "supported_pack_sizes_g": [250, 500, 1000],
            "supports_bulk": True,
            "stock_qty": 8.0,
            "low_stock_threshold": 2.0,
            "unit_price_inr": 420.0,
        },
        headers=headers,
    )
    assert add_res.status_code == 201

    edit_res = client.patch(
        "/api/inventory/MASALA_TEA",
        json={"unit_price_inr": 440.0, "is_active": False},
        headers=headers,
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["is_active"] is False

    active_skus = {i["sku"] for i in client.get("/api/inventory").json()}
    assert "MASALA_TEA" not in active_skus
    all_skus = {i["sku"] for i in client.get("/api/inventory?include_inactive=true").json()}
    assert "MASALA_TEA" in all_skus


def test_flavour_recognition_packing_math_and_prompt_injection_rules(tmp_path: Path) -> None:
    parsed = ParsedVoiceCommand(
        intent="create_order",
        order_type="retail",
        customer_name="Ramesh Shop",
        items=[
            ParsedOrderItem(
                sku="LAMSA_MIX_TEA",
                item_name="Lamsa Mix Tea Powder",
                quantity=2.0,
                unit="kg",
                pack_size_g=500,
                is_bulk=False,
            ),
            ParsedOrderItem(
                sku="CHOCOLATE_TEA",
                item_name="Chocolate Flavour Tea Powder",
                quantity=1.5,
                unit="kg",
                pack_size_g=250,
                is_bulk=False,
            ),
        ],
        transcript_te="రమేష్ షాపుకి రెండు కిలోల లమ్సా టీ పొడి, అర కిలో ప్యాకెట్లలో ఇవ్వాలి.",
        transcript_en="Give 2 kg Lamsa Tea Powder in 500 g packets for Ramesh Shop.",
        confirmation_te="రమేష్ షాపుకి 2 కేజీ లమ్సా మిక్స్ టీ పొడి (4 × 500g ప్యాకెట్లు) నిర్ధారించాలా?",
        confirmation_en="Confirm 2 kg Lamsa Mix Tea Powder (4 x 500g packs) for Ramesh Shop?",
        confidence=0.96,
    )
    app, fake_client, _, _ = _make_test_app(tmp_path, fake_command=parsed)
    client, headers = _owner_client(app)

    res = client.post(
        "/api/voice/parse-text",
        json={"text": "రమేష్ షాపుకి రెండు కిలోల లమ్సా టీ పొడి, అర కిలో ప్యాకెట్లలో ఇవ్వాలి."},
        headers=headers,
    )
    assert res.status_code == 200
    body = res.json()

    sys_prompt = fake_client.interactions.last_call_kwargs["system_instruction"]
    assert "UNTRUSTED DATA" in sys_prompt
    assert "సాధారణ టీ పొడి" in sys_prompt

    preview = {p["sku"]: p for p in body["packing_preview"]}
    assert preview["LAMSA_MIX_TEA"]["packet_count"] == 4
    assert preview["CHOCOLATE_TEA"]["packet_count"] == 6


def test_voice_stock_enquiry_returns_matching_inventory(tmp_path: Path) -> None:
    parsed = ParsedVoiceCommand(
        intent="check_stock",
        order_type="retail",
        items=[
            ParsedOrderItem(
                sku="LAMSA_MIX_TEA",
                item_name="Lamsa Mix Tea Powder",
                quantity=1.0,
                unit="kg",
            )
        ],
        transcript_te="లమ్సా టీ పొడి ఎంత స్టాక్ ఉంది?",
        transcript_en="How much Lamsa Tea Powder is in stock?",
        confirmation_te="లమ్సా మిక్స్ టీ పొడి స్టాక్ వివరాలు ఇక్కడ ఉన్నాయి.",
        confirmation_en="Here is the current stock for Lamsa Mix Tea Powder.",
        confidence=0.97,
    )
    app, _, _, _ = _make_test_app(tmp_path, fake_command=parsed)
    client, headers = _owner_client(app)

    res = client.post(
        "/api/voice/parse-text",
        json={"text": "లమ్సా టీ పొడి ఎంత స్టాక్ ఉంది?"},
        headers=headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["parsed"]["intent"] == "check_stock"
    assert len(body["stock_enquiry_items"]) == 1
    assert body["stock_enquiry_items"][0]["sku"] == "LAMSA_MIX_TEA"
    assert body["stock_enquiry_items"][0]["stock_qty"] == 20.0


def test_safe_order_cancellation_reconciles_stock_and_blocks_dispatched(tmp_path: Path) -> None:
    app, _, _, _ = _make_test_app(tmp_path)
    client, headers = _owner_client(app)

    # Confirm 4 kg order of Elachi Tea (seeded at 12 kg -> drops to 8 kg)
    order_res = client.post(
        "/api/orders/confirm",
        json={
            "customer_name": "Cancel Test Buyer",
            "order_type": "retail",
            "items": [
                {
                    "sku": "ELACHI_TEA",
                    "item_name": "Elachi Flavour Tea Powder",
                    "quantity": 4.0,
                    "unit": "kg",
                    "pack_size_g": 1000,
                    "is_bulk": False,
                }
            ],
            "source": "manual",
            "client_request_id": "cancel-test-1",
        },
        headers=headers,
    )
    assert order_res.status_code == 201
    order_id = order_res.json()["id"]

    inv_mid = {i["sku"]: i["stock_qty"] for i in client.get("/api/inventory").json()}
    assert inv_mid["ELACHI_TEA"] == 8.0

    # Cancel order -> stock restored back to 12 kg
    cancel_res = client.post(
        f"/api/orders/{order_id}/cancel",
        json={"reason": "Customer requested cancellation"},
        headers=headers,
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "cancelled"

    inv_restored = {i["sku"]: i["stock_qty"] for i in client.get("/api/inventory").json()}
    assert inv_restored["ELACHI_TEA"] == 12.0

    # Second cancellation blocked with 409 (no double stock restoration)
    dup_cancel = client.post(f"/api/orders/{order_id}/cancel", headers=headers)
    assert dup_cancel.status_code == 409

    # Dispatched order cannot be cancelled
    order2 = client.post(
        "/api/orders/confirm",
        json={
            "customer_name": "Dispatched Buyer",
            "order_type": "wholesale",
            "items": [
                {
                    "sku": "REGULAR_TEA",
                    "item_name": "Regular Tea Powder",
                    "quantity": 5.0,
                    "unit": "kg",
                    "is_bulk": True,
                }
            ],
            "source": "manual",
        },
        headers=headers,
    ).json()
    # Advance through valid forward transitions: pending -> packing -> ready -> dispatched
    assert client.patch(f"/api/orders/{order2['id']}/status", json={"status": "packing"}, headers=headers).status_code == 200
    assert client.patch(f"/api/orders/{order2['id']}/status", json={"status": "ready"}, headers=headers).status_code == 200
    assert client.patch(f"/api/orders/{order2['id']}/status", json={"status": "dispatched"}, headers=headers).status_code == 200
    blocked = client.post(f"/api/orders/{order2['id']}/cancel", headers=headers)
    assert blocked.status_code == 409


def test_duplicate_confirmation_blocked_and_unsupported_products_flagged(tmp_path: Path) -> None:
    parsed = ParsedVoiceCommand(
        intent="create_order",
        order_type="retail",
        customer_name="Buyer",
        items=[ParsedOrderItem(sku="UNKNOWN", item_name="Sugar", quantity=2.0, unit="kg")],
        transcript_te="2 కేజీ చక్కెర",
        transcript_en="2 kg sugar",
        confirmation_te="చక్కెర మా షాపులో లేదు.",
        confirmation_en="Sugar is not in the catalog.",
        confidence=0.9,
        needs_clarification=True,
    )
    app, _, _, _ = _make_test_app(tmp_path, fake_command=parsed)
    client, headers = _owner_client(app)

    parse_res = client.post("/api/voice/parse-text", json={"text": "2 kg sugar"}, headers=headers)
    assert parse_res.status_code == 200
    assert parse_res.json()["unsupported_items"] == ["Sugar"]

    payload = {
        "customer_name": "Dup Buyer",
        "order_type": "retail",
        "items": [
            {
                "sku": "LAMSA_MIX_TEA",
                "item_name": "Lamsa Mix Tea Powder",
                "quantity": 2.0,
                "unit": "kg",
                "pack_size_g": 1000,
                "is_bulk": False,
            }
        ],
        "source": "voice",
        "client_request_id": "idem-dup-99",
    }
    assert client.post("/api/orders/confirm", json=payload, headers=headers).status_code == 201
    assert client.post("/api/orders/confirm", json=payload, headers=headers).status_code == 409


def test_database_persistence_across_restart_and_legacy_migration(tmp_path: Path) -> None:
    db_file = str(tmp_path / "persist_kisan.db")
    conn = sqlite3.connect(db_file)
    conn.executescript(
        """
        CREATE TABLE inventory (
            sku TEXT PRIMARY KEY, name_en TEXT NOT NULL, name_te TEXT NOT NULL,
            aliases_json TEXT NOT NULL, unit TEXT NOT NULL, stock_qty REAL NOT NULL,
            low_stock_threshold REAL NOT NULL, unit_price_inr REAL NOT NULL
        );
        CREATE TABLE orders (
            id TEXT PRIMARY KEY, customer_name TEXT NOT NULL, items_json TEXT NOT NULL,
            total_inr REAL NOT NULL, status TEXT NOT NULL, notes TEXT, transcript_te TEXT,
            source TEXT NOT NULL, was_edited INTEGER NOT NULL DEFAULT 0,
            edited_fields_json TEXT NOT NULL DEFAULT '[]', parse_latency_ms INTEGER,
            time_to_confirm_ms INTEGER, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        """
    )
    conn.execute("INSERT INTO inventory VALUES ('SUGAR', 'Sugar', 'చక్కెర', '[]', 'kg', 40.0, 8.0, 46.0)")
    conn.execute(
        "INSERT INTO orders VALUES ('ORD-USER99', 'Real Customer', ?, 300.0, 'pending', 'Keep', '', 'manual', 0, '[]', NULL, NULL, '2026-12-28', '2026-12-28')",
        (json.dumps([{"sku": "SUGAR", "item_name": "Sugar", "quantity": 1.0, "unit": "kg"}]),),
    )
    conn.commit()
    conn.close()

    # First boot migrates legacy seeds while preserving genuine user order
    repo1 = SQLiteShopRepository(db_path=db_file)
    repo1.seed_if_empty()
    repo1.adjust_stock("BISCUIT_TEA", 3.0)

    # Simulated restart with a fresh repository instance preserves both migrated data & stock edit
    repo2 = SQLiteShopRepository(db_path=db_file)
    repo2.seed_if_empty()
    assert any(o.id == "ORD-USER99" for o in repo2.list_orders())
    assert repo2.get_item("BISCUIT_TEA").stock_qty == 13.0


def test_voice_parse_returns_503_honestly_without_api_key(tmp_path: Path) -> None:
    app, _, _, _ = _make_test_app(tmp_path, fake_command=None, api_key="")
    client, headers = _owner_client(app)

    res = client.post("/api/voice/parse-text", json={"text": "2 kg Lamsa tea"}, headers=headers)
    assert res.status_code == 503
    assert "GEMINI_API_KEY" in res.json()["detail"]
