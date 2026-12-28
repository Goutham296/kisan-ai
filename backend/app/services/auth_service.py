from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, Optional, Protocol

from app.config import Settings

SessionRole = Literal["owner", "demo"]

PIN_ITERATIONS = 120_000
GLOBAL_PIN_LIMIT_KEY = "__global_owner_pin__"


def hash_pin(pin: str, salt: Optional[str] = None) -> str:
    """Hash a 6-digit PIN using PBKDF2-HMAC-SHA256."""
    actual_salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        pin.encode("utf-8"),
        actual_salt.encode("utf-8"),
        PIN_ITERATIONS,
    ).hex()
    return f"pbkdf2_sha256${actual_salt}${digest}"


def verify_pin(pin: str, stored_hash: str) -> bool:
    """Constant-time verification of a PIN against a PBKDF2-HMAC-SHA256 hash."""
    parts = stored_hash.split("$")
    if len(parts) != 3 or parts[0] != "pbkdf2_sha256":
        return False
    _, salt, expected_hex = parts
    candidate = hash_pin(pin, salt=salt).split("$")[2]
    return hmac.compare_digest(candidate, expected_hex)


@dataclass(frozen=True)
class SessionInfo:
    role: SessionRole
    issued_at: int
    expires_at: int
    csrf_token: str
    session_id: str
    demo_session_id: Optional[str] = None


class RateLimitExceededError(RuntimeError):
    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = retry_after_seconds
        super().__init__(
            f"Too many requests or failed PIN attempts. Please try again in {retry_after_seconds} seconds."
        )


class AuthStateStore(Protocol):
    """Durable persistence contract for auth config, PIN rate limits, revoked sessions, and daily voice caps."""

    def get_config(self, key: str) -> Optional[str]: ...
    def set_config(self, key: str, value: str) -> None: ...
    def get_rate_limit(self, client_key: str) -> tuple[int, float]: ...
    def set_rate_limit(self, client_key: str, failed_attempts: int, locked_until: float) -> None: ...
    def delete_rate_limit(self, client_key: str) -> None: ...
    def revoke_session(self, session_id: str, expires_at: int, now: int) -> None: ...
    def is_session_revoked(self, session_id: str) -> bool: ...
    def increment_voice_daily_usage(self, day_key: str, daily_limit: int) -> None: ...


class SQLiteAuthStateStore:
    """Local SQLite-backed auth state store for development and tests."""

    def __init__(self, auth_db_path: str) -> None:
        self.auth_db_path = auth_db_path
        if auth_db_path != ":memory:":
            Path(auth_db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.auth_db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS auth_config (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS auth_rate_limits (
                    client_key TEXT PRIMARY KEY,
                    failed_attempts INTEGER NOT NULL DEFAULT 0,
                    locked_until REAL NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS revoked_sessions (
                    session_id TEXT PRIMARY KEY,
                    expires_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS voice_daily_usage (
                    day_key TEXT PRIMARY KEY,
                    call_count INTEGER NOT NULL DEFAULT 0
                );
                """
            )

    def get_config(self, key: str) -> Optional[str]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT value FROM auth_config WHERE key = ?", (key,)
            ).fetchone()
            return str(row["value"]) if row else None

    def set_config(self, key: str, value: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO auth_config (key, value) VALUES (?, ?)",
                (key, value),
            )

    def get_rate_limit(self, client_key: str) -> tuple[int, float]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT failed_attempts, locked_until FROM auth_rate_limits WHERE client_key = ?",
                (client_key,),
            ).fetchone()
            if not row:
                return (0, 0.0)
            return (int(row["failed_attempts"]), float(row["locked_until"]))

    def set_rate_limit(self, client_key: str, failed_attempts: int, locked_until: float) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO auth_rate_limits (client_key, failed_attempts, locked_until)
                VALUES (?, ?, ?)
                ON CONFLICT(client_key) DO UPDATE SET
                    failed_attempts = excluded.failed_attempts,
                    locked_until = excluded.locked_until
                """,
                (client_key, failed_attempts, locked_until),
            )

    def delete_rate_limit(self, client_key: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM auth_rate_limits WHERE client_key = ?", (client_key,))

    def revoke_session(self, session_id: str, expires_at: int, now: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM revoked_sessions WHERE expires_at < ?", (now,))
            conn.execute(
                "INSERT OR REPLACE INTO revoked_sessions (session_id, expires_at) VALUES (?, ?)",
                (session_id, expires_at),
            )

    def is_session_revoked(self, session_id: str) -> bool:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT session_id FROM revoked_sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            return row is not None

    def increment_voice_daily_usage(self, day_key: str, daily_limit: int) -> None:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                "SELECT call_count FROM voice_daily_usage WHERE day_key = ?",
                (day_key,),
            ).fetchone()
            current_daily = int(row["call_count"]) if row else 0
            if current_daily >= daily_limit:
                raise RateLimitExceededError(3600)
            conn.execute(
                """
                INSERT INTO voice_daily_usage (day_key, call_count) VALUES (?, 1)
                ON CONFLICT(day_key) DO UPDATE SET call_count = call_count + 1
                """,
                (day_key,),
            )


class FirestoreAuthStateStore:
    """Durable Firestore-backed auth state store for Cloud Run production deployments (P0-2)."""

    def __init__(
        self,
        project_id: Optional[str] = None,
        database: str = "(default)",
        client: Any = None,
    ) -> None:
        self._project_id = project_id or None
        self._database = database or "(default)"
        self._client = client

    def _get_client(self) -> Any:
        if self._client is None:
            from google.cloud import firestore  # type: ignore[import-untyped]

            self._client = firestore.Client(
                project=self._project_id,
                database=self._database,
            )
        return self._client

    @staticmethod
    def _safe_doc_id(raw_key: str) -> str:
        # Hash arbitrary keys (e.g. IPv6 or proxy strings) so Firestore doc IDs never contain '/'.
        if raw_key == GLOBAL_PIN_LIMIT_KEY or raw_key.isalnum():
            return raw_key
        return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:32]

    def get_config(self, key: str) -> Optional[str]:
        doc = self._get_client().collection("auth_config").document(key).get()
        if not doc.exists:
            return None
        data = doc.to_dict() or {}
        val = data.get("value")
        return str(val) if val is not None else None

    def set_config(self, key: str, value: str) -> None:
        self._get_client().collection("auth_config").document(key).set({"value": value})

    def get_rate_limit(self, client_key: str) -> tuple[int, float]:
        doc_id = self._safe_doc_id(client_key)
        doc = self._get_client().collection("auth_rate_limits").document(doc_id).get()
        if not doc.exists:
            return (0, 0.0)
        data = doc.to_dict() or {}
        return (int(data.get("failed_attempts", 0)), float(data.get("locked_until", 0.0)))

    def set_rate_limit(self, client_key: str, failed_attempts: int, locked_until: float) -> None:
        doc_id = self._safe_doc_id(client_key)
        self._get_client().collection("auth_rate_limits").document(doc_id).set(
            {
                "client_key": client_key,
                "failed_attempts": int(failed_attempts),
                "locked_until": float(locked_until),
            }
        )

    def delete_rate_limit(self, client_key: str) -> None:
        doc_id = self._safe_doc_id(client_key)
        self._get_client().collection("auth_rate_limits").document(doc_id).delete()

    def revoke_session(self, session_id: str, expires_at: int, now: int) -> None:
        # Store expires_at so Firestore TTL policies can auto-expire revoked session docs.
        self._get_client().collection("revoked_sessions").document(session_id).set(
            {"session_id": session_id, "expires_at": int(expires_at), "revoked_at": int(now)}
        )

    def is_session_revoked(self, session_id: str) -> bool:
        doc = self._get_client().collection("revoked_sessions").document(session_id).get()
        return bool(doc.exists)

    def increment_voice_daily_usage(self, day_key: str, daily_limit: int) -> None:
        client = self._get_client()
        doc_ref = client.collection("voice_daily_usage").document(day_key)

        if hasattr(client, "transaction"):
            try:
                from google.cloud import firestore  # type: ignore[import-untyped]

                @firestore.transactional
                def _txn_increment(transaction: Any) -> None:
                    snap = doc_ref.get(transaction=transaction)
                    current = int((snap.to_dict() or {}).get("call_count", 0)) if snap.exists else 0
                    if current >= daily_limit:
                        raise RateLimitExceededError(3600)
                    transaction.set(doc_ref, {"day_key": day_key, "call_count": current + 1})

                _txn_increment(client.transaction())
                return
            except ImportError:
                pass

        # Fallback for fake/mock clients without google-cloud-firestore transactional decorator
        snap = doc_ref.get()
        current = int((snap.to_dict() or {}).get("call_count", 0)) if snap.exists else 0
        if current >= daily_limit:
            raise RateLimitExceededError(3600)
        doc_ref.set({"day_key": day_key, "call_count": current + 1})


class AuthService:
    """Persistent 6-digit owner PIN auth, spoof-resistant brute-force protection, signed sessions, and CSRF."""

    def __init__(
        self,
        settings: Settings,
        auth_db_path: str = ":memory:",
        store: Optional[AuthStateStore] = None,
    ) -> None:
        self.settings = settings
        self.auth_db_path = auth_db_path
        self.store: AuthStateStore = store or SQLiteAuthStateStore(auth_db_path)
        self._signing_key = self._resolve_signing_key()
        self._voice_hits: dict[str, list[float]] = {}

    def _resolve_signing_key(self) -> bytes:
        if self.settings.session_signing_key.strip():
            return self.settings.session_signing_key.strip().encode("utf-8")
        existing = self.store.get_config("session_signing_key")
        if existing:
            return existing.encode("utf-8")
        generated = secrets.token_hex(32)
        self.store.set_config("session_signing_key", generated)
        return generated.encode("utf-8")

    def get_owner_pin_hash(self) -> Optional[str]:
        if self.settings.owner_pin_hash.strip():
            return self.settings.owner_pin_hash.strip()
        return self.store.get_config("owner_pin_hash")

    def is_pin_configured(self) -> bool:
        return self.get_owner_pin_hash() is not None

    def setup_owner_pin(self, pin: str) -> None:
        if not self.settings.can_setup_pin_publicly:
            raise PermissionError(
                "Public first-time PIN setup is disabled in production. Provision OWNER_PIN_HASH via Secret Manager."
            )
        if self.is_pin_configured():
            raise ValueError("Owner PIN is already configured.")
        if not (len(pin) == 6 and pin.isdigit()):
            raise ValueError("Owner PIN must be exactly 6 digits.")
        hashed = hash_pin(pin)
        self.store.set_config("owner_pin_hash", hashed)

    def _check_bucket(self, key: str, now: float) -> None:
        _, locked_until = self.store.get_rate_limit(key)
        if locked_until > now:
            remaining = int(locked_until - now) + 1
            raise RateLimitExceededError(remaining)

    def _increment_bucket(self, key: str, max_attempts: int, now: float) -> None:
        attempts, _ = self.store.get_rate_limit(key)
        attempts += 1
        locked_until = 0.0
        if attempts >= max_attempts:
            locked_until = now + self.settings.rate_limit_window_seconds
            attempts = 0
        self.store.set_rate_limit(key, attempts, locked_until)

    def authenticate_owner_pin(self, pin: str, client_key: str) -> bool:
        now = time.time()
        # Check both per-client and global owner PIN buckets (defeats X-Forwarded-For spoofing)
        self._check_bucket(GLOBAL_PIN_LIMIT_KEY, now)
        self._check_bucket(client_key, now)

        stored_hash = self.get_owner_pin_hash()
        if not stored_hash:
            return False
        if verify_pin(pin, stored_hash):
            self.store.delete_rate_limit(client_key)
            self.store.delete_rate_limit(GLOBAL_PIN_LIMIT_KEY)
            return True

        self._increment_bucket(client_key, self.settings.rate_limit_max_attempts, now)
        self._increment_bucket(
            GLOBAL_PIN_LIMIT_KEY, self.settings.rate_limit_global_max_attempts, now
        )
        return False

    def revoke_session(self, session: SessionInfo) -> None:
        """Persistently revoke a logged-out session so replayed cookies return 401 (L2)."""
        if not session.session_id:
            return
        now = int(time.time())
        self.store.revoke_session(session.session_id, session.expires_at, now)

    def _is_revoked(self, session_id: str) -> bool:
        if not session_id:
            return False
        return self.store.is_session_revoked(session_id)

    def check_voice_rate_limit(self, session_id: str, client_key: str = "unknown") -> None:
        """Enforce per-session, per-client, and global daily Gemini limits before calling model (H4/P1-1)."""
        now = time.time()
        cutoff = now - 60.0

        # 1. Per-session 1-minute window (primary fair limit per user/judge)
        sess_key = f"s:{session_id}"
        sess_hits = [ts for ts in self._voice_hits.get(sess_key, []) if ts > cutoff]
        if len(sess_hits) >= self.settings.voice_rate_limit_per_minute:
            retry_after = max(1, int(sess_hits[0] + 60.0 - now) + 1)
            raise RateLimitExceededError(retry_after)

        # 2. Per-client 1-minute window (higher ceiling for shared proxy/venue NAT IPs, still blocks login-loop abuse)
        cli_key = f"c:{client_key}"
        cli_hits = [ts for ts in self._voice_hits.get(cli_key, []) if ts > cutoff]
        if len(cli_hits) >= self.settings.voice_client_rate_limit_per_minute:
            retry_after = max(1, int(cli_hits[0] + 60.0 - now) + 1)
            raise RateLimitExceededError(retry_after)

        # 3. Durable global daily cap
        day_key = time.strftime("%Y-%m-%d", time.gmtime(now))
        self.store.increment_voice_daily_usage(day_key, self.settings.voice_daily_limit)

        sess_hits.append(now)
        cli_hits.append(now)
        self._voice_hits[sess_key] = sess_hits
        self._voice_hits[cli_key] = cli_hits

    def create_session_token(
        self,
        role: SessionRole,
        ttl_override: Optional[int] = None,
    ) -> tuple[str, SessionInfo]:
        now = int(time.time())
        ttl = ttl_override if ttl_override is not None else self.settings.session_ttl_seconds
        expires_at = now + ttl
        csrf_token = secrets.token_urlsafe(24)
        session_id = secrets.token_hex(12)
        demo_session_id = secrets.token_hex(8) if role == "demo" else None
        payload = {
            "role": role,
            "iat": now,
            "exp": expires_at,
            "csrf": csrf_token,
            "sid": session_id,
            "dsid": demo_session_id,
        }
        raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        b64 = base64.urlsafe_b64encode(raw).decode("ascii")
        sig = hmac.new(self._signing_key, b64.encode("ascii"), hashlib.sha256).hexdigest()
        return f"{b64}.{sig}", SessionInfo(
            role=role,
            issued_at=now,
            expires_at=expires_at,
            csrf_token=csrf_token,
            session_id=session_id,
            demo_session_id=demo_session_id,
        )

    def verify_session_token(self, token: Optional[str]) -> Optional[SessionInfo]:
        if not token or "." not in token:
            return None
        b64, sig = token.rsplit(".", 1)
        expected_sig = hmac.new(
            self._signing_key, b64.encode("ascii"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        try:
            payload = json.loads(base64.urlsafe_b64decode(b64.encode("ascii")).decode("utf-8"))
        except Exception:
            return None
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        role = payload.get("role")
        if role not in ("owner", "demo"):
            return None
        sid = str(payload.get("sid", ""))
        if self._is_revoked(sid):
            return None
        return SessionInfo(
            role=role,
            issued_at=int(payload["iat"]),
            expires_at=int(payload["exp"]),
            csrf_token=str(payload["csrf"]),
            session_id=sid,
            demo_session_id=payload.get("dsid"),
        )
