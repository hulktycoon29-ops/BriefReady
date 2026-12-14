"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover
    def load_dotenv(dotenv_path=None, override=False):
        if not dotenv_path or not Path(dotenv_path).is_file():
            return False
        for line in Path(dotenv_path).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key, val = key.strip(), val.strip().strip('"').strip("'")
            if override or key not in os.environ:
                os.environ[key] = val
        return True

BACKEND_ROOT = Path(__file__).resolve().parent.parent
WORKSPACE_ROOT = BACKEND_ROOT.parent
DEFAULT_AI_DIR = WORKSPACE_ROOT / "BriefReady-AI" / "BriefReady-AI" / "BriefReady-AI"

# Load backend .env first if present, then fall back to AI .env for GROQ_API_KEY/GROQ_MODEL
# without overwriting already-set environment variables.
load_dotenv(BACKEND_ROOT / ".env", override=False)
if (DEFAULT_AI_DIR / ".env").exists():
    load_dotenv(DEFAULT_AI_DIR / ".env", override=False)


def _parse_csv(value: str | None, default: list[str]) -> list[str]:
    if not value:
        return default
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseModel):
    """Validated runtime settings for development and production."""

    app_env: Literal["development", "production", "test"] = Field(
        default_factory=lambda: os.getenv("APP_ENV", "development").lower()  # type: ignore[arg-type]
    )
    host: str = Field(default_factory=lambda: os.getenv("BACKEND_HOST", "127.0.0.1"))
    port: int = Field(default_factory=lambda: int(os.getenv("BACKEND_PORT", "8000")))

    # AI Pipeline
    ai_project_dir: Path = Field(
        default_factory=lambda: Path(os.getenv("AI_PROJECT_DIR", str(DEFAULT_AI_DIR))).resolve()
    )
    groq_api_key: str = Field(default_factory=lambda: os.getenv("GROQ_API_KEY", ""))
    groq_model: str = Field(default_factory=lambda: os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"))
    ai_timeout_seconds: float = Field(
        default_factory=lambda: float(os.getenv("AI_TIMEOUT_SECONDS", "90"))
    )
    ai_max_concurrency: int = Field(
        default_factory=lambda: int(os.getenv("AI_MAX_CONCURRENCY", "4"))
    )
    ai_fast_mode: bool = Field(
        default_factory=lambda: os.getenv("AI_FAST_MODE", "true").lower() in ("1", "true", "yes")
    )

    # Validation limits
    min_request_chars: int = 20
    max_request_chars: int = 20000
    max_answer_chars: int = 1500
    max_history_entries: int = 40
    max_body_bytes: int = Field(
        default_factory=lambda: int(os.getenv("MAX_BODY_BYTES", "65536"))
    )

    # CORS & Origin protection
    cors_origins: list[str] = Field(
        default_factory=lambda: _parse_csv(
            os.getenv("CORS_ORIGINS"),
            ["http://localhost:3000", "http://127.0.0.1:3000"],
        )
    )
    enforce_https: bool = Field(
        default_factory=lambda: os.getenv("ENFORCE_HTTPS", "false").lower() in ("1", "true", "yes")
    )

    # Session & Cookie Security
    session_secret: str = Field(
        default_factory=lambda: os.getenv("SESSION_SECRET") or secrets.token_urlsafe(32)
    )
    session_cookie_name: str = "briefready_session"
    session_ttl_seconds: int = Field(
        default_factory=lambda: int(os.getenv("SESSION_TTL_SECONDS", "7200"))
    )
    max_sessions: int = Field(
        default_factory=lambda: int(os.getenv("MAX_SESSIONS", "2000"))
    )
    cookie_secure: bool = Field(
        default_factory=lambda: os.getenv(
            "COOKIE_SECURE",
            "true" if os.getenv("APP_ENV", "development").lower() == "production" else "false",
        ).lower()
        in ("1", "true", "yes")
    )
    cookie_samesite: Literal["lax", "strict", "none"] = Field(
        default_factory=lambda: os.getenv("COOKIE_SAMESITE", "lax").lower()  # type: ignore[arg-type]
    )

    # Rate Limiting
    rate_limit_analyze_per_minute: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_ANALYZE_PER_MINUTE", "10"))
    )
    rate_limit_reply_per_minute: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_REPLY_PER_MINUTE", "15"))
    )
    rate_limit_health_per_minute: int = Field(
        default_factory=lambda: int(os.getenv("RATE_LIMIT_HEALTH_PER_MINUTE", "60"))
    )

    # Logging
    log_level: str = Field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
