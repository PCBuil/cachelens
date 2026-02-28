import os
from pathlib import Path

from dotenv import load_dotenv

APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent

# Load env from project root first, then app/.env as an override fallback.
load_dotenv(PROJECT_DIR / ".env")
load_dotenv(APP_DIR / ".env", override=True)


def _as_bool(value: str, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret")
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///cachelens.db")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin")
    DAILY_FREE_LIMIT = int(os.getenv("DAILY_FREE_LIMIT", "10"))
    APP_BASE_URL = os.getenv("APP_BASE_URL", "http://localhost:5000")
    ADSENSE_CLIENT_ID = os.getenv("ADSENSE_CLIENT_ID", "")
    ADSENSE_ENABLED = _as_bool(os.getenv("ADSENSE_ENABLED", "0"), default=False)
    ADSENSE_SLOT_TOP = os.getenv("ADSENSE_SLOT_TOP", "")
    ADSENSE_SLOT_MID = os.getenv("ADSENSE_SLOT_MID", "")
