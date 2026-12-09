"""Centralized configuration for TravelMind AI loaded from environment variables."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Application settings sourced safely from environment variables."""

    BASE_DIR: Path = BASE_DIR
    SECRET_KEY: str = os.getenv("SECRET_KEY", "travelmind-dev-fallback-key")
    FLASK_ENV: str = os.getenv("FLASK_ENV", "development")
    FLASK_DEBUG: bool = os.getenv("FLASK_DEBUG", "false").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }

    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
    GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
    GEMINI_FALLBACK_MODEL: str = os.getenv("GEMINI_FALLBACK_MODEL", "").strip()
    DEMO_MODE_FORCED: bool = os.getenv("DEMO_MODE", "false").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }

    # Resolve SQLite path cleanly relative to project root when using default sqlite URI
    _raw_db_url: str = os.getenv("DATABASE_URL", "").strip()
    if _raw_db_url:
        if _raw_db_url.startswith("sqlite:///") and not _raw_db_url.startswith("sqlite:////"):
            _db_rel = _raw_db_url.replace("sqlite:///", "", 1)
            SQLALCHEMY_DATABASE_URI: str = f"sqlite:///{(BASE_DIR / _db_rel).as_posix()}"
        else:
            SQLALCHEMY_DATABASE_URI = _raw_db_url
    else:
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{(BASE_DIR / 'travelmind.db').as_posix()}"

    GENERATED_REPORTS_DIR: Path = BASE_DIR / "generated_reports"
    HOST: str = os.getenv("HOST", "0.0.0.0" if os.getenv("RENDER") else "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "5000"))

    MAX_TRIP_DAYS: int = 21
    REQUEST_TIMEOUT_SECONDS: int = 45

    @classmethod
    def has_valid_api_key(cls) -> bool:
        """Return True only when a non-placeholder Gemini API key is present."""
        key = os.getenv("GEMINI_API_KEY", cls.GEMINI_API_KEY).strip()
        if not key:
            return False
        placeholder_prefixes = ("your_", "replace_", "example", "demo_")
        return not key.lower().startswith(placeholder_prefixes)

    @classmethod
    def is_demo_mode(cls) -> bool:
        """Demo mode activates if forced via env var or when no valid API key exists."""
        forced = os.getenv("DEMO_MODE", str(cls.DEMO_MODE_FORCED)).strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        return forced or not cls.has_valid_api_key()
