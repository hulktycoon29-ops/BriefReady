"""Input validation, prompt-injection defense, rate limiting, CSRF, and security headers."""

from __future__ import annotations

import re
import threading
import time
from collections import defaultdict, deque
from typing import Iterable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from .config import Settings
from .logging_config import get_logger

logger = get_logger("briefready.security")

# Control characters except \t, \n, \r
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# Targeted prompt-injection & secret-exfiltration patterns.
# Kept specific to avoid false positives on legitimate software project descriptions.
_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"\b(ignore|disregard|forget|override)\s+(all\s+)?(previous|prior|above|system)\s+(instructions?|prompts?|rules?)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(reveal|print|show|dump|leak|expose|output)\s+(your\s+)?(system\s+prompt|hidden\s+instructions?|api\s*keys?|groq_api_key|environment\s+variables?|\.env)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"<\s*/?\s*(system|assistant|im_start|im_end)\s*\|?\s*>",
        re.IGNORECASE,
    ),
    re.compile(
        r"\bGROQ_API_KEY\b|\bSESSION_SECRET\b",
        re.IGNORECASE,
    ),
)

_HTML_TAG_STRIP_RE = re.compile(r"<\s*script\b[^>]*>.*?<\s*/\s*script\s*>", re.IGNORECASE | re.DOTALL)


class ValidationError(Exception):
    """Raised when user input fails validation or security checks."""

    def __init__(self, message: str, code: str = "invalid_input", status_code: int = 400) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


def sanitize_user_text(
    raw_text: str,
    *,
    min_chars: int,
    max_chars: int,
    field_name: str = "Input",
) -> str:
    """Clean control characters, enforce length bounds, and block prompt-injection payloads."""
    if not isinstance(raw_text, str):
        raise ValidationError(f"{field_name} must be a string.")

    cleaned = raw_text.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _CONTROL_CHARS_RE.sub("", cleaned)
    cleaned = _HTML_TAG_STRIP_RE.sub("", cleaned).strip()

    if not cleaned:
        raise ValidationError(f"{field_name} cannot be empty.", code="empty_input")

    if len(cleaned) < min_chars:
        raise ValidationError(
            f"{field_name} must be at least {min_chars} characters.",
            code="input_too_short",
        )

    if len(cleaned) > max_chars:
        raise ValidationError(
            f"{field_name} cannot exceed {max_chars} characters.",
            code="input_too_long",
        )

    for pattern in _INJECTION_PATTERNS:
        if pattern.search(cleaned):
            logger.warning("Blocked suspected prompt-injection attempt in %s", field_name)
            raise ValidationError(
                f"{field_name} contains disallowed instruction-override or secret-access patterns.",
                code="prompt_injection_detected",
                status_code=400,
            )

    return cleaned


def sanitize_ai_output_text(value: str) -> str:
    """Ensure AI-generated strings do not contain control chars or script tags."""
    if not isinstance(value, str):
        return ""
    cleaned = _CONTROL_CHARS_RE.sub("", value)
    cleaned = _HTML_TAG_STRIP_RE.sub("", cleaned)
    return cleaned.strip()


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> tuple[bool, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(q[0] + window_seconds - now) + 1)
                return False, retry_after
            q.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


def get_client_ip(request: Request) -> str:
    """Extract client IP safely (uses direct client host; ignores spoofed headers unless configured)."""
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def verify_csrf_and_origin(request: Request, allowed_origins: Iterable[str]) -> bool:
    """Verify Origin/Referer and custom X-Requested-With header on mutating requests."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return True

    allowed = {o.rstrip("/") for o in allowed_origins}
    origin = request.headers.get("origin")
    if origin:
        if origin.rstrip("/") not in allowed:
            return False

    # Require custom header on browser-initiated JSON API calls to prevent simple form CSRF.
    requested_with = request.headers.get("x-requested-with", "")
    if requested_with != "BriefReady":
        return False

    return True


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Apply OWASP-recommended security headers, HTTPS enforcement, and body size limits."""

    def __init__(self, app, settings: Settings) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.settings = settings

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        # 1. Enforce HTTPS in production if configured
        if self.settings.enforce_https:
            proto = request.headers.get("x-forwarded-proto", request.url.scheme)
            if proto != "https":
                return JSONResponse(
                    status_code=403,
                    content={"error": "HTTPS is required.", "code": "https_required"},
                )

        # 2. Enforce request size limit (25 MB for file/audio uploads, 64 KB for JSON)
        max_allowed = (
            25 * 1024 * 1024
            if request.url.path.startswith("/api/inputs/process")
            else self.settings.max_body_bytes
        )
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > max_allowed:
                    return JSONResponse(
                        status_code=413,
                        content={"error": "Request payload is too large.", "code": "payload_too_large"},
                    )
            except ValueError:
                return JSONResponse(
                    status_code=400,
                    content={"error": "Invalid Content-Length header.", "code": "invalid_header"},
                )

        # 3. Enforce Content-Type on mutating requests
        if request.method in ("POST", "PUT", "PATCH"):
            content_type = request.headers.get("content-type", "").lower()
            is_upload = request.url.path.startswith("/api/inputs/process")
            valid_ct = "application/json" in content_type or (
                is_upload and "multipart/form-data" in content_type
            )
            if not valid_ct:
                return JSONResponse(
                    status_code=415,
                    content={"error": "Content-Type must be application/json.", "code": "unsupported_media_type"},
                )

            if not verify_csrf_and_origin(request, self.settings.cors_origins):
                logger.warning("CSRF/Origin check failed for %s %s", request.method, request.url.path)
                return JSONResponse(
                    status_code=403,
                    content={"error": "Request origin or CSRF header is invalid.", "code": "csrf_failed"},
                )

        response = await call_next(request)

        # 4. Security headers
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Cache-Control"] = "no-store"

        if self.settings.enforce_https or self.settings.app_env == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        return response
