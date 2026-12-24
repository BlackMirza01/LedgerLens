from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# project root: .../02-LedgerLens
ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LEDGERLENS_")

    secret_key: str = "ledgerlens-dev-secret-change-me"
    database_url: str = f"sqlite:///{ROOT / 'ledgerlens.db'}"
    upload_dir: Path = ROOT / "uploads"
    token_expire_minutes: int = 60 * 24
    api_port: int = 8102
    approval_threshold: float = 1000.0
    # how close amounts need to be for fuzzy dupe match
    fuzzy_amount_tol: float = 0.50
    fuzzy_date_days: int = 3
    low_confidence: float = 0.75


settings = Settings()
settings.upload_dir.mkdir(parents=True, exist_ok=True)
