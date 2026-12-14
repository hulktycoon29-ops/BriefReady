"""FastAPI application entrypoint for BriefReady Backend."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .ai_bridge import AIBridge, AIPipelineError
from .config import Settings, get_settings
from .database import create_tables
from .logging_config import configure_logging, get_logger
from .routers import auth, inputs, projects, sharing
from .schemas import (
    AnalyzeReplyRequest,
    AnalyzeRequest,
    HealthResponse,
    ProjectAnalysisResponse,
)
from .planning_schemas import (
    PlanGenerateRequest,
    ProjectPlan,
    ScopeCheckRequest,
    ScopeCheckResponse,
)
from .planning_service import check_scope_change, generate_project_plan
from .security import (
    SecurityHeadersMiddleware,
    SlidingWindowRateLimiter,
    ValidationError,
    get_client_ip,
    sanitize_user_text,
)
from .session_store import SessionError, SessionStore


def create_app(
    settings: Settings | None = None,
    ai_bridge: AIBridge | None = None,
    session_store: SessionStore | None = None,
    rate_limiter: SlidingWindowRateLimiter | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)
    logger = get_logger("briefready.api")

    bridge = ai_bridge or AIBridge(cfg)
    sessions = session_store or SessionStore(
        secret=cfg.session_secret,
        ttl_seconds=cfg.session_ttl_seconds,
        max_sessions=cfg.max_sessions,
    )
    limiter = rate_limiter or SlidingWindowRateLimiter()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        create_tables()
        if not bridge.is_ready:
            bridge.startup_load()
        yield

    app = FastAPI(
        title="BriefReady API",
        version="1.0.0",
        docs_url="/docs" if cfg.app_env == "development" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if cfg.app_env == "development" else None,
        lifespan=lifespan,
    )

    app.state.settings = cfg
    app.state.ai_bridge = bridge
    app.state.session_store = sessions
    app.state.rate_limiter = limiter

    # Security headers, HTTPS enforcement, body-size, and CSRF checks
    app.add_middleware(SecurityHeadersMiddleware, settings=cfg)

    # CORS configured strictly from environment origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Requested-With"],
        max_age=600,
    )

    # ------------------------------------------------------------------
    # Exception Handlers (never expose stack traces or internal details)
    # ------------------------------------------------------------------

    @app.exception_handler(ValidationError)
    async def handle_validation_error(_req: Request, exc: ValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.message, "code": exc.code},
        )

    @app.exception_handler(SessionError)
    async def handle_session_error(_req: Request, exc: SessionError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.message, "code": exc.code},
        )

    @app.exception_handler(AIPipelineError)
    async def handle_ai_error(_req: Request, exc: AIPipelineError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": exc.message, "code": exc.code},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_pydantic_error(_req: Request, _exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": "Request payload is invalid or missing required fields.",
                "code": "invalid_request_schema",
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_req: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled internal error (%s)", type(exc).__name__)
        return JSONResponse(
            status_code=500,
            content={
                "error": "An unexpected internal error occurred. Please try again later.",
                "code": "internal_server_error",
            },
        )

    def _enforce_rate_limit(request: Request, bucket: str, limit: int) -> JSONResponse | None:
        client_ip = get_client_ip(request)
        allowed, retry_after = limiter.check(f"{bucket}:{client_ip}", limit=limit, window_seconds=60)
        if not allowed:
            logger.warning("Rate limit exceeded on %s for client=%s", bucket, client_ip)
            return JSONResponse(
                status_code=429,
                headers={"Retry-After": str(retry_after)},
                content={
                    "error": f"Too many requests. Please wait {retry_after} seconds and try again.",
                    "code": "rate_limit_exceeded",
                },
            )
        return None

    # ------------------------------------------------------------------
    # Endpoints
    # ------------------------------------------------------------------

    @app.get("/api/health", response_model=HealthResponse)
    async def health_check(request: Request):
        rate_limited = _enforce_rate_limit(request, "health", cfg.rate_limit_health_per_minute)
        if rate_limited:
            return rate_limited

        ready = bridge.is_ready
        return HealthResponse(
            status="ok" if ready else "degraded",
            aiReady=ready,
            modelLoaded=bridge.model_loaded,
        )

    @app.post("/api/analyze", response_model=ProjectAnalysisResponse)
    async def analyze_project(
        payload: AnalyzeRequest,
        request: Request,
        response: Response,
    ):
        rate_limited = _enforce_rate_limit(request, "analyze", cfg.rate_limit_analyze_per_minute)
        if rate_limited:
            return rate_limited

        cleaned_request = sanitize_user_text(
            payload.originalRequest,
            min_chars=cfg.min_request_chars,
            max_chars=cfg.max_request_chars,
            field_name="Project request",
        )

        analysis = await bridge.analyze_initial(cleaned_request)

        question_ids = [q.id for q in analysis.questions]
        _session, cookie_value = sessions.create_session(cleaned_request, question_ids)

        response.set_cookie(
            key=cfg.session_cookie_name,
            value=cookie_value,
            max_age=cfg.session_ttl_seconds,
            httponly=True,
            secure=cfg.cookie_secure,
            samesite=cfg.cookie_samesite,
            path="/",
        )

        return analysis

    @app.post("/api/analyze-reply", response_model=ProjectAnalysisResponse)
    async def analyze_reply(
        payload: AnalyzeReplyRequest,
        request: Request,
    ):
        rate_limited = _enforce_rate_limit(request, "analyze_reply", cfg.rate_limit_reply_per_minute)
        if rate_limited:
            return rate_limited

        cookie_val = request.cookies.get(cfg.session_cookie_name)
        session = sessions.get_verified_session(cookie_val)

        cleaned_original = sanitize_user_text(
            payload.originalRequest,
            min_chars=cfg.min_request_chars,
            max_chars=cfg.max_request_chars,
            field_name="Project request",
        )

        if cleaned_original != session.original_request:
            logger.warning("Session originalRequest mismatch for session_id=%s", session.session_id)
            raise SessionError(
                "Original project request does not match the active session.",
                code="session_mismatch",
                status_code=403,
            )

        sanitized_history: list[dict] = []
        for entry in payload.history:
            if entry.questionId not in session.known_question_ids:
                raise ValidationError(
                    f"Unknown or invalid question identifier: {entry.questionId}",
                    code="invalid_question_id",
                    status_code=400,
                )

            cleaned_question = sanitize_user_text(
                entry.question,
                min_chars=1,
                max_chars=1000,
                field_name="Clarification question",
            )
            cleaned_answer = sanitize_user_text(
                entry.answer,
                min_chars=1,
                max_chars=cfg.max_answer_chars,
                field_name="Clarification answer",
            )

            sanitized_history.append(
                {
                    "id": entry.id,
                    "questionId": entry.questionId,
                    "question": cleaned_question,
                    "answer": cleaned_answer,
                    "round": entry.round,
                    "submittedAt": entry.submittedAt,
                }
            )

        analysis = await bridge.analyze_reply(session.original_request, sanitized_history)

        new_question_ids = [q.id for q in analysis.questions]
        sessions.update_session_questions_and_history(
            session,
            new_question_ids=new_question_ids,
            history=sanitized_history,
        )

        return analysis

    @app.post("/api/plan/generate", response_model=ProjectPlan)
    async def generate_plan_endpoint(request: Request, body: PlanGenerateRequest) -> ProjectPlan:
        """Generate a draft milestone/task plan from confirmed requirements."""
        client_ip = get_client_ip(request)
        allowed, _ = limiter.check(
            f"plan:{client_ip}",
            limit=cfg.rate_limit_analyze_per_minute,
            window_seconds=60,
        )
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please wait a minute and try again."},
            )
        try:
            return generate_project_plan(body, cfg)
        except Exception as exc:
            logger.exception("Plan generation failed: %s", exc)
            return JSONResponse(
                status_code=503,
                content={"detail": "Project planning service is currently unavailable."},
            )

    @app.post("/api/plan/scope-check", response_model=ScopeCheckResponse)
    async def scope_check_endpoint(request: Request, body: ScopeCheckRequest) -> ScopeCheckResponse:
        """Compare a new client request against the approved baseline scope."""
        client_ip = get_client_ip(request)
        allowed, _ = limiter.check(
            f"scope:{client_ip}",
            limit=cfg.rate_limit_reply_per_minute,
            window_seconds=60,
        )
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please wait a minute and try again."},
            )
        cleaned_req = sanitize_user_text(
            body.newRequest,
            min_chars=10,
            max_chars=5000,
            field_name="New client request",
        )
        sanitized_body = body.model_copy(update={"newRequest": cleaned_req})
        try:
            return check_scope_change(sanitized_body, cfg)
        except Exception as exc:
            logger.exception("Scope check failed: %s", exc)
            return JSONResponse(
                status_code=503,
                content={"detail": "Scope comparison service is currently unavailable."},
            )

    app.include_router(auth.router)
    app.include_router(projects.router)
    app.include_router(sharing.router)
    app.include_router(inputs.router)

    return app


app = create_app()
