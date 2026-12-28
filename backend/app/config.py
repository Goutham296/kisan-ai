from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"  # "development" | "production"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: float = 20.0
    storage_backend: str = "sqlite"  # "sqlite" | "firestore"
    sqlite_db_path: str = str(BASE_DIR / "backend" / "data" / "kisan_ai.db")
    demo_sessions_dir: str = str(BASE_DIR / "backend" / "data" / "demo_sessions")
    gcp_project_id: str = ""
    firestore_database: str = "(default)"
    max_audio_bytes: int = 5 * 1024 * 1024  # 5 MB cap

    # Authentication, rate-limiting & session security (never hardcode a default production PIN)
    owner_pin_hash: str = ""
    allow_public_pin_setup: bool = True  # Automatically forced False when app_env == "production"
    session_signing_key: str = ""
    session_ttl_seconds: int = 8 * 3600  # 8 hours
    cookie_secure: bool = False  # Set True behind HTTPS on Cloud Run
    rate_limit_max_attempts: int = 5
    rate_limit_global_max_attempts: int = 10
    rate_limit_window_seconds: int = 300  # 5 minutes
    voice_rate_limit_per_minute: int = 20
    voice_client_rate_limit_per_minute: int = 60
    voice_daily_limit: int = 200
    max_demo_sessions: int = 50
    demo_session_ttl_seconds: int = 3600  # 1 hour

    @property
    def can_setup_pin_publicly(self) -> bool:
        return self.app_env.strip().lower() != "production" and self.allow_public_pin_setup


def get_settings() -> Settings:
    return Settings()
