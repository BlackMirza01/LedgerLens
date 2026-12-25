from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDERS = ("change-me", "changeme", "dev-secret", "replace-me")

# project root: .../02-LedgerLens
ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LEDGERLENS_", env_file=".env", extra="ignore")

    secret_key: str = Field(min_length=32)
    database_url: str = f"sqlite:///{ROOT / 'ledgerlens.db'}"
    upload_dir: Path = ROOT / "uploads"
    token_expire_minutes: int = 60 * 24
    api_port: int = 8102
    approval_threshold: float = 1000.0
    # how close amounts need to be for fuzzy dupe match
    fuzzy_amount_tol: float = 0.50
    fuzzy_date_days: int = 3
    low_confidence: float = 0.75
    max_upload_bytes: int = 10 * 1024 * 1024
    # Shared password for the demo users; a random one is generated when empty
    demo_password: str = ""
    login_max_failures: int = 5
    login_window_seconds: int = 900

    @field_validator("secret_key")
    @classmethod
    def _no_placeholder(cls, value: str) -> str:
        if any(p in value.lower() for p in _PLACEHOLDERS):
            raise ValueError("secret_key must not be a placeholder value")
        return value


settings = Settings()  # type: ignore[call-arg]
settings.upload_dir.mkdir(parents=True, exist_ok=True)
