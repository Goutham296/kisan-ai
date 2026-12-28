"""Independent baseline QA regression tests (adapted only to use tmp_path/dist
so the live frontend/dist build is never deleted; all 6 security assertions preserved verbatim).
"""

from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from test_api import _make_test_app, _owner_client

from app.config import Settings
from app.main import create_app
from app.repositories.sqlite_repo import SQLiteShopRepository
from app.services.auth_service import AuthService


def stock(c):
    return next(i["stock_qty"] for i in c.get("/api/inventory").json() if i["sku"] == "LAMSA_MIX_TEA")


def order(qty=1, request_id="qa-1"):
    return dict(
        customer_name="Synthetic QA",
        order_type="retail",
        source="manual",
        client_request_id=request_id,
        items=[
            dict(
                sku="LAMSA_MIX_TEA",
                item_name="Lamsa",
                quantity=qty,
                unit="kg",
                pack_size_g=500,
                is_bulk=False,
            )
        ],
    )


def test_restock_retry(tmp_path):
    app, *_ = _make_test_app(tmp_path)
    c, h = _owner_client(app)
    before = stock(c)
    p = dict(sku="LAMSA_MIX_TEA", delta_qty=5, client_request_id="restock-qa")
    assert c.post("/api/inventory/restock", json=p, headers=h).status_code == 200
    c.post("/api/inventory/restock", json=p, headers=h)
    assert stock(c) == before + 5


def test_dispatched_cannot_reopen(tmp_path):
    app, *_ = _make_test_app(tmp_path)
    c, h = _owner_client(app)
    r = c.post("/api/orders/confirm", json=order(), headers=h)
    assert r.status_code == 201
    url = "/api/orders/" + r.json()["id"] + "/status"
    for s in ["packing", "ready", "dispatched"]:
        assert c.patch(url, json={"status": s}, headers=h).status_code == 200
    assert c.patch(url, json={"status": "pending"}, headers=h).status_code in (400, 409, 422)


def test_spoofed_pin_limit(tmp_path):
    app, *_ = _make_test_app(tmp_path)
    c, h = _owner_client(app)
    c.post("/api/auth/logout")
    for i in range(5):
        assert (
            c.post(
                "/api/auth/login",
                json={"pin": "999999"},
                headers={"X-Forwarded-For": f"192.0.2.{i + 1}"},
            ).status_code
            == 401
        )
    assert (
        c.post(
            "/api/auth/login",
            json={"pin": "246810"},
            headers={"X-Forwarded-For": "192.0.2.99"},
        ).status_code
        == 429
    )


def test_concurrent_duplicate(tmp_path):
    app, *_ = _make_test_app(tmp_path)
    c, h = _owner_client(app)
    before = stock(c)
    with ThreadPoolExecutor(max_workers=5) as pool:
        codes = list(
            pool.map(lambda _: c.post("/api/orders/confirm", json=order(), headers=h).status_code, range(5))
        )
    assert sorted(codes) == [201, 409, 409, 409, 409]
    assert stock(c) == before - 1


def test_judges_isolated_from_each_other(tmp_path):
    app, *_ = _make_test_app(tmp_path)
    a, b = TestClient(app), TestClient(app)
    h = {"X-CSRF-Token": a.post("/api/auth/demo-login").json()["csrf_token"]}
    b.post("/api/auth/demo-login")
    before = stock(b)
    assert a.post("/api/orders/confirm", json=order(), headers=h).status_code == 201
    assert stock(b) == before


def test_spa_symlink_containment(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("QA index", encoding="utf-8")
    sentinel = tmp_path / "sentinel.txt"
    sentinel.write_text("SYNTHETIC_PRIVATE_QA", encoding="utf-8")
    link = dist / "qa-link.txt"
    link.symlink_to(sentinel)

    db_file = str(tmp_path / "qa_spa.db")
    settings = Settings(
        storage_backend="sqlite",
        sqlite_db_path=db_file,
        demo_sessions_dir=str(tmp_path / "demo_sessions"),
        cookie_secure=False,
    )
    repo = SQLiteShopRepository(db_path=db_file)
    auth = AuthService(settings=settings, auth_db_path=db_file)
    app = create_app(
        settings=settings,
        repo=repo,
        auth_service=auth,
        frontend_dist_override=dist,
    )
    r = TestClient(app).get("/qa-link.txt")
    assert "SYNTHETIC_PRIVATE_QA" not in r.text
