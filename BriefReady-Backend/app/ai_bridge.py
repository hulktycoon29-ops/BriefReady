"""AI Pipeline integration bridge wrapping BriefReady-AI's contract_adapter.py."""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path
from typing import Any

from .config import Settings
from .logging_config import get_logger
from .response_mapper import map_adapter_result_to_frontend
from .schemas import ProjectAnalysisResponse

logger = get_logger("briefready.ai_bridge")


class AIPipelineError(Exception):
    """Raised when the AI pipeline fails, times out, or returns invalid data."""

    def __init__(self, message: str, code: str = "ai_pipeline_error", status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class AIBridge:
    """Manages trusted model loading, concurrency limits, timeouts, and AI inference."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._semaphore = asyncio.Semaphore(settings.ai_max_concurrency)
        self._adapter: Any = None
        self._model_loaded: bool = False
        self._startup_error: str | None = None

    @property
    def is_ready(self) -> bool:
        return self._model_loaded and bool(self.settings.groq_api_key) and self._adapter is not None

    @property
    def model_loaded(self) -> bool:
        return self._model_loaded

    def _validate_ai_assets(self, ai_dir: Path) -> None:
        if not ai_dir.exists() or not ai_dir.is_dir():
            raise AIPipelineError("AI pipeline directory is unavailable.", code="ai_unavailable", status_code=503)

        required_files = [
            "contract_adapter.py",
            "requirement_extraction.py",
            "gap_analysis.py",
            "question_generation.py",
            "deliverables_generation.py",
            "domain_model.pkl",
            "tfidf_vectorizer.pkl",
        ]
        for fname in required_files:
            candidate = (ai_dir / fname).resolve()
            if candidate.parent != ai_dir.resolve() or not candidate.is_file():
                raise AIPipelineError(
                    f"Required AI asset missing or outside trusted path: {fname}",
                    code="model_asset_error",
                    status_code=503,
                )

    def startup_load(self) -> None:
        """Load contract_adapter and warm up the classifier & TF-IDF vectorizer once."""
        ai_dir = self.settings.ai_project_dir
        try:
            self._validate_ai_assets(ai_dir)
            if str(ai_dir) not in sys.path:
                sys.path.insert(0, str(ai_dir))

            import contract_adapter  # type: ignore[import-not-found]

            # Warmup loads domain_model.pkl & tfidf_vectorizer.pkl once and verifies compatibility
            warmup = contract_adapter.detect_domain("Build a responsive business website with contact form.")
            if not isinstance(warmup, dict) or "domain" not in warmup:
                raise AIPipelineError("Domain classifier warmup returned invalid structure.", code="model_load_failed")

            self._adapter = contract_adapter
            self._model_loaded = True
            self._startup_error = None
            logger.info("AI pipeline loaded successfully (warmup domain=%s)", warmup.get("domain"))
        except Exception as exc:
            self._model_loaded = False
            self._startup_error = str(exc)
            logger.exception("Failed to initialize AI pipeline on startup")

    def _run_adapter_sync(self, text: str) -> dict[str, Any]:
        if not self._adapter or not self._model_loaded:
            raise AIPipelineError("AI models are not loaded.", code="ai_unavailable", status_code=503)
        if not self.settings.groq_api_key:
            raise AIPipelineError("AI provider credentials are not configured.", code="ai_unavailable", status_code=503)

        # Standard path: use contract_adapter.analyze_request directly when within 5000 chars
        if len(text) <= self._adapter.MAX_CHARS:
            return self._adapter.analyze_request(text, full_brief=False, fast=self.settings.ai_fast_mode)

        # Extended path for multi-round clarification replies where originalRequest + history > 5000 chars:
        # Run the exact same contract_adapter pipeline steps without truncating the user's clarification history.
        domain = self._adapter.detect_domain(text)
        self._adapter._patch_quote_validation()
        from requirement_extraction import extract_requirements  # type: ignore[import-not-found]
        from gap_analysis import analyze_gaps  # type: ignore[import-not-found]
        from question_generation import generate_questions  # type: ignore[import-not-found]
        from deliverables_generation import generate_deliverables  # type: ignore[import-not-found]

        hint = None if domain["domain"] == "unknown" else domain["domain"]
        ext = self._adapter._with_retry("extract", lambda: extract_requirements(text, detected_domain=hint))
        gap = None
        qs = None
        dl = None
        try:
            gap = self._adapter._with_retry("gaps", lambda: analyze_gaps(ext, text))
        except self._adapter.AdapterError:
            gap = None
        if gap is not None:
            try:
                qs = self._adapter._with_retry(
                    "questions", lambda: generate_questions(text, ext, gap, detected_domain=hint)
                )
            except self._adapter.AdapterError:
                qs = None
        if not self.settings.ai_fast_mode and gap is not None and qs is not None:
            try:
                dl = self._adapter._with_retry(
                    "deliverables", lambda: generate_deliverables(text, ext, gap, qs, detected_domain=hint)
                )
            except self._adapter.AdapterError:
                dl = None

        return self._adapter.convert(text, domain, ext, gap, qs, dl, None)

    def _run_reply_fast_sync(self, text: str) -> dict[str, Any]:
        """Fast re-analysis for clarification replies: skips the separate analyze_gaps
        LLM call by deriving gaps directly from extract_requirements output."""
        if not self._adapter or not self._model_loaded:
            raise AIPipelineError("AI models are not loaded.", code="ai_unavailable", status_code=503)
        if not self.settings.groq_api_key:
            raise AIPipelineError("AI provider credentials are not configured.", code="ai_unavailable", status_code=503)

        domain = self._adapter.detect_domain(text)
        self._adapter._patch_quote_validation()
        from requirement_extraction import extract_requirements  # type: ignore[import-not-found]
        from question_generation import generate_questions  # type: ignore[import-not-found]

        hint = None if domain["domain"] == "unknown" else domain["domain"]
        ext = self._adapter._with_retry("extract", lambda: extract_requirements(text, detected_domain=hint))

        # Build lightweight gap structure directly from extraction output (saves 1 full LLM call)
        high_gaps = [
            {
                "topic": m.get("topic", ""),
                "reason": m.get("reason", ""),
                "category": "business",
                "resolution_owner": "client",
                "related_requirement": "",
            }
            for m in ext.get("missing_information", [])
            if m.get("topic")
        ]
        clarifications = [
            {
                "original_statement": r.get("evidence_quote", ""),
                "reason": f"'{r.get('requirement', '')}' needs clarification.",
            }
            for r in ext.get("requirements", [])
            if r.get("status") == "unclear" and r.get("evidence_quote")
        ]
        gap = {
            "high_priority_gaps": high_gaps,
            "medium_priority_gaps": [],
            "low_priority_gaps": [],
            "clarification_needed": clarifications,
            "overall_assessment": "Derived from updated requirements.",
        }

        qs = None
        if high_gaps or clarifications:
            try:
                qs = self._adapter._with_retry(
                    "questions", lambda: generate_questions(text, ext, gap, detected_domain=hint)
                )
            except self._adapter.AdapterError:
                qs = None

        return self._adapter.convert(text, domain, ext, gap, qs, dl=None, br=None)

    async def analyze_initial(self, cleaned_request: str) -> ProjectAnalysisResponse:
        """Run fast initial project analysis via contract_adapter, with compact retry for long docs."""
        try:
            return await self._execute_pipeline(
                cleaned_request,
                clarification_offset=None,
                history=None,
                use_fast_reply=True,
            )
        except AIPipelineError as exc:
            if exc.status_code == 502 and len(cleaned_request) > 4500:
                return await self._execute_pipeline(
                    cleaned_request[:4500],
                    clarification_offset=None,
                    history=None,
                    use_fast_reply=True,
                )
            raise

    async def analyze_reply(
        self,
        cleaned_original_request: str,
        history: list[dict[str, Any]],
    ) -> ProjectAnalysisResponse:
        """Re-run analysis combining the preserved original request and all clarification rounds."""
        # Deduplicate to latest answer per questionId while keeping chronological order for updated answers
        latest_by_qid: dict[str, dict[str, Any]] = {}
        ordered_qids: list[str] = []
        for entry in history:
            qid = entry["questionId"]
            if qid not in latest_by_qid:
                ordered_qids.append(qid)
            latest_by_qid[qid] = entry

        clarification_header = "\n\nClient clarifications:\n"
        clarification_lines = [
            f"- Question: {latest_by_qid[qid]['question']} Answer: {latest_by_qid[qid]['answer']}"
            for qid in ordered_qids
        ]
        clarification_offset = len(cleaned_original_request) + len(clarification_header)
        combined_text = cleaned_original_request + clarification_header + "\n".join(clarification_lines)

        return await self._execute_pipeline(
            combined_text,
            clarification_offset=clarification_offset,
            history=history,
            use_fast_reply=True,
        )

    async def _execute_pipeline(
        self,
        text: str,
        *,
        clarification_offset: int | None,
        history: list[dict[str, Any]] | None,
        use_fast_reply: bool = False,
    ) -> ProjectAnalysisResponse:
        if not self.is_ready:
            raise AIPipelineError(
                "AI analysis service is currently unavailable.",
                code="ai_unavailable",
                status_code=503,
            )

        started = time.monotonic()
        try:
            runner = (
                self._run_reply_fast_sync
                if (use_fast_reply and hasattr(self._adapter, "_patch_quote_validation"))
                else self._run_adapter_sync
            )
            async with self._semaphore:
                raw_result = await asyncio.wait_for(
                    asyncio.to_thread(runner, text),
                    timeout=self.settings.ai_timeout_seconds,
                )
        except asyncio.TimeoutError as exc:
            logger.error("AI inference timed out after %.1fs", self.settings.ai_timeout_seconds)
            raise AIPipelineError(
                "Analysis timed out while waiting for the AI service. Please try again.",
                code="ai_timeout",
                status_code=504,
            ) from exc
        except AIPipelineError:
            raise
        except Exception as exc:
            # Never leak internal stack traces, keys, or file paths
            err_name = type(exc).__name__
            logger.error("AI inference failed (%s)", err_name)
            if "RateLimit" in err_name or "429" in str(exc):
                raise AIPipelineError(
                    "AI provider is temporarily rate-limited. Please wait a moment and try again.",
                    code="ai_rate_limited",
                    status_code=503,
                ) from exc
            raise AIPipelineError(
                "Unable to complete AI analysis right now. Please try again shortly.",
                code="ai_provider_error",
                status_code=502,
            ) from exc

        elapsed = round(time.monotonic() - started, 2)
        try:
            mapped = map_adapter_result_to_frontend(
                raw_result,
                clarification_offset=clarification_offset,
                history=history,
            )
        except Exception as exc:
            logger.error("AI response validation/mapping failed: %s", type(exc).__name__)
            raise AIPipelineError(
                "AI returned an unexpected response format. Please try again.",
                code="invalid_ai_output",
                status_code=502,
            ) from exc

        logger.info(
            "AI analysis completed in %.2fs (domain=%s, confirmed=%d, unclear=%d, missing=%d, questions=%d)",
            elapsed,
            mapped.projectDomain,
            len(mapped.confirmed),
            len(mapped.unclear),
            len(mapped.missing),
            len(mapped.questions),
        )
        return mapped
