"""Server-side session and clarification history management with HMAC-signed cookies."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from dataclasses import dataclass, field


@dataclass
class AnalysisSession:
    session_id: str
    owner_token: str
    original_request: str
    known_question_ids: set[str] = field(default_factory=set)
    history: list[dict] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)


class SessionError(Exception):
    """Raised on missing, expired, or unauthorized session access."""

    def __init__(self, message: str, code: str = "session_error", status_code: int = 403) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class SessionStore:
    """Thread-safe in-memory session store with TTL eviction and HMAC cookie signing."""

    def __init__(self, secret: str, ttl_seconds: int = 7200, max_sessions: int = 2000) -> None:
        self._secret = secret.encode("utf-8")
        self._ttl_seconds = ttl_seconds
        self._max_sessions = max_sessions
        self._lock = threading.Lock()
        self._sessions: dict[str, AnalysisSession] = {}

    def _sign(self, payload: str) -> str:
        sig = hmac.new(self._secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()
        return f"{payload}.{sig}"

    def _verify(self, cookie_value: str) -> tuple[str, str] | None:
        if not cookie_value or "." not in cookie_value:
            return None
        try:
            payload, sig = cookie_value.rsplit(".", 1)
        except ValueError:
            return None
        expected = hmac.new(self._secret, payload.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        parts = payload.split(":", 1)
        if len(parts) != 2:
            return None
        return parts[0], parts[1]

    def _evict_expired_locked(self) -> None:
        now = time.time()
        expired = [
            sid
            for sid, sess in self._sessions.items()
            if (now - sess.updated_at) > self._ttl_seconds
        ]
        for sid in expired:
            del self._sessions[sid]

        # If still at capacity, evict oldest sessions
        if len(self._sessions) >= self._max_sessions:
            by_age = sorted(self._sessions.items(), key=lambda item: item[1].updated_at)
            to_remove = len(self._sessions) - self._max_sessions + 1
            for sid, _ in by_age[:to_remove]:
                del self._sessions[sid]

    def create_session(self, original_request: str, question_ids: list[str]) -> tuple[AnalysisSession, str]:
        """Create a new analysis session and return (session, signed_cookie_value)."""
        session_id = secrets.token_urlsafe(18)
        owner_token = secrets.token_urlsafe(24)
        session = AnalysisSession(
            session_id=session_id,
            owner_token=owner_token,
            original_request=original_request,
            known_question_ids=set(question_ids),
        )
        with self._lock:
            self._evict_expired_locked()
            self._sessions[session_id] = session

        cookie_val = self._sign(f"{session_id}:{owner_token}")
        return session, cookie_val

    def get_verified_session(self, cookie_value: str | None) -> AnalysisSession:
        """Verify signed cookie and return the owned session, or raise SessionError."""
        if not cookie_value:
            raise SessionError(
                "Missing analysis session. Please start by analyzing a project request.",
                code="missing_session",
                status_code=401,
            )

        parsed = self._verify(cookie_value)
        if parsed is None:
            raise SessionError(
                "Invalid or tampered session token.",
                code="invalid_session",
                status_code=403,
            )

        session_id, owner_token = parsed
        with self._lock:
            self._evict_expired_locked()
            session = self._sessions.get(session_id)
            if session is None:
                raise SessionError(
                    "Analysis session has expired. Please run a new analysis.",
                    code="session_expired",
                    status_code=401,
                )
            if not hmac.compare_digest(session.owner_token, owner_token):
                raise SessionError(
                    "Unauthorized session access.",
                    code="unauthorized_session",
                    status_code=403,
                )
            return session

    def update_session_questions_and_history(
        self,
        session: AnalysisSession,
        new_question_ids: list[str],
        history: list[dict],
    ) -> None:
        """Update session's known question IDs and preserved history."""
        with self._lock:
            session.known_question_ids.update(new_question_ids)
            session.history = list(history)
            session.updated_at = time.time()

    def clear(self) -> None:
        with self._lock:
            self._sessions.clear()
