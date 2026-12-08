"""Maps contract_adapter output into the exact Frontend ProjectAnalysisResponse schema."""

from __future__ import annotations

import re
from typing import Any

from .schemas import (
    ClarificationQuestion,
    ConfirmedRequirement,
    EditableBrief,
    MissingRequirement,
    ProjectAnalysisResponse,
    UnclearRequirement,
)
from .security import sanitize_ai_output_text

_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Budget", ("budget", "cost", "price", "pricing", "rupees", "dollars", "usd", "inr", "spend")),
    ("Timeline", ("timeline", "launch", "deadline", "date", "when", "week", "month", "schedule", "delivery")),
    ("Design", ("design", "style", "look", "feel", "color", "theme", "brand", "modern", "layout", "ui", "ux")),
    ("Content", ("content", "text", "copy", "photo", "image", "video", "logo", "asset")),
    ("Features", ("feature", "function", "payment", "checkout", "login", "account", "search", "cart", "booking", "integration")),
    ("Scope", ("page", "pages", "section", "scope", "platform", "device", "mobile", "audience", "goal")),
)

_CATEGORY_PLACEHOLDERS: dict[str, str] = {
    "Budget": "e.g. Around $1,500–$3,000 (or flexible based on scope)",
    "Timeline": "e.g. Target launch in 4–6 weeks",
    "Design": "e.g. Clean, minimalist layout with neutral colors and reference links",
    "Content": "e.g. We will provide all text, logo, and product images",
    "Features": "e.g. Online checkout with cards/UPI and a contact form",
    "Scope": "e.g. 5 main pages: Home, Services, About, Portfolio, Contact",
    "General": "Enter your clarification details...",
}


def _capitalize_first(text: str) -> str:
    text = text.strip()
    if not text:
        return text
    return text[0].upper() + text[1:]


def _infer_category(question_text: str, related_item: str = "") -> str:
    combined = f"{question_text} {related_item}".lower()
    for category, keywords in _CATEGORY_KEYWORDS:
        if any(re.search(rf"\b{re.escape(kw)}\b", combined) for kw in keywords):
            return category
    return "General"


def _join_or_tbc(items: list[str]) -> str:
    cleaned = [i for i in items if i]
    if not cleaned:
        return "To be confirmed"
    return ", ".join(cleaned)


def map_adapter_result_to_frontend(
    raw: dict[str, Any],
    *,
    clarification_offset: int | None = None,
    history: list[dict[str, Any]] | None = None,
) -> ProjectAnalysisResponse:
    """Convert contract_adapter JSON output into validated ProjectAnalysisResponse."""
    if not isinstance(raw, dict):
        raise ValueError("AI pipeline returned non-object result.")

    raw_domain = sanitize_ai_output_text(str(raw.get("domain", "unknown")))
    project_domain = "General" if not raw_domain or raw_domain.lower() == "unknown" else raw_domain

    requirements = raw.get("requirements")
    if not isinstance(requirements, list):
        raise ValueError("AI pipeline result missing 'requirements' list.")

    confirmed: list[ConfirmedRequirement] = []
    unclear: list[UnclearRequirement] = []
    missing: list[MissingRequirement] = []

    req_by_id: dict[str, dict[str, Any]] = {}

    pages_items: list[str] = []
    feature_items: list[str] = []
    design_items: list[str] = []
    timeline_items: list[str] = []
    content_items: list[str] = []

    latest_round = max((int(h.get("round", 1)) for h in (history or [])), default=1)

    for req in requirements:
        if not isinstance(req, dict):
            continue
        req_id = sanitize_ai_output_text(str(req.get("id", "")))
        title = _capitalize_first(sanitize_ai_output_text(str(req.get("item", ""))))
        status = str(req.get("status", "")).lower()
        quote = sanitize_ai_output_text(str(req.get("quote") or ""))
        quote_start = req.get("quoteStart")
        quote_verified = bool(req.get("quoteVerified", False))

        if not req_id or not title:
            continue

        req_by_id[req_id] = req

        if status == "confirmed":
            # Never fabricate supporting evidence; require verified quote from contract_adapter
            if not quote or not quote_verified:
                unclear.append(
                    UnclearRequirement(
                        id=req_id,
                        title=title,
                        supportingPhrase="To be confirmed",
                        reason="Requirement could not be verified against an exact quote in the request.",
                    )
                )
                continue

            source_label = "Original request"
            if (
                clarification_offset is not None
                and isinstance(quote_start, int)
                and quote_start >= clarification_offset
            ):
                source_label = f"Client reply (Round {latest_round})"

            confirmed.append(
                ConfirmedRequirement(
                    id=req_id,
                    title=title,
                    supportingPhrase=quote,
                    sourceLabel=source_label,
                )
            )

            lowered = f"{title} {quote}".lower()
            if any(w in lowered for w in ("page", "pages", "section", "home", "about", "contact", "gallery", "menu")):
                pages_items.append(title)
            if any(w in lowered for w in ("design", "style", "color", "theme", "brand", "layout", "look")):
                design_items.append(title)
            if any(w in lowered for w in ("timeline", "launch", "deadline", "before ", "week", "month", "date")):
                timeline_items.append(quote)
            if any(w in lowered for w in ("content", "photo", "image", "text", "copy", "logo", "video")):
                content_items.append(title)
            feature_items.append(title)

        elif status == "unclear":
            phrase = quote if quote else "To be confirmed"
            reason = (
                f'"{phrase}" is ambiguous and needs specific details or examples.'
                if quote
                else f'"{title}" lacks specific detail and needs clarification.'
            )
            unclear.append(
                UnclearRequirement(
                    id=req_id,
                    title=title,
                    supportingPhrase=phrase,
                    reason=reason,
                )
            )

        elif status == "missing":
            missing.append(
                MissingRequirement(
                    id=req_id,
                    title=title,
                    explanation=f"{title} was not specified in the client request.",
                )
            )

    # Map questions
    raw_questions = raw.get("questions")
    if not isinstance(raw_questions, list):
        raise ValueError("AI pipeline result missing 'questions' list.")

    questions: list[ClarificationQuestion] = []
    for idx, q in enumerate(raw_questions, start=1):
        if not isinstance(q, dict):
            continue
        q_id = sanitize_ai_output_text(str(q.get("id") or f"q{idx}"))
        q_text = sanitize_ai_output_text(str(q.get("text") or q.get("question") or ""))
        if not q_text:
            continue
        priority_raw = q.get("priority", idx)
        priority = int(priority_raw) if isinstance(priority_raw, int) else idx
        related_to = str(q.get("relatedTo") or "")
        related_item = str(req_by_id.get(related_to, {}).get("item", ""))
        category = _infer_category(q_text, related_item)
        placeholder = _CATEGORY_PLACEHOLDERS.get(category, _CATEGORY_PLACEHOLDERS["General"])

        questions.append(
            ClarificationQuestion(
                id=q_id,
                question=q_text,
                priority=priority,
                category=category,
                placeholder=placeholder,
            )
        )

    # Map deliverables (array of strings matching Frontend interface)
    raw_deliverables = raw.get("deliverables")
    if not isinstance(raw_deliverables, list):
        raise ValueError("AI pipeline result missing 'deliverables' list.")

    deliverables: list[str] = []
    seen_deliv: set[str] = set()
    for d in raw_deliverables:
        if isinstance(d, dict):
            label = sanitize_ai_output_text(str(d.get("label") or d.get("name") or ""))
        elif isinstance(d, str):
            label = sanitize_ai_output_text(d)
        else:
            continue
        if label and label.casefold() not in seen_deliv:
            seen_deliv.add(label.casefold())
            deliverables.append(label)

    # Map brief
    raw_brief = raw.get("brief") if isinstance(raw.get("brief"), dict) else {}
    project_title = sanitize_ai_output_text(str(raw_brief.get("project") or ""))
    if confirmed:
        confirmed_summary = "; ".join(c.title for c in confirmed[:4])
        overview = (
            f"{project_title} ({project_domain}): {confirmed_summary}."
            if project_title
            else f"{project_domain} project covering: {confirmed_summary}."
        )
    else:
        overview = project_title or "Project scope pending client clarification."

    brief = EditableBrief(
        projectOverview=overview,
        projectDomain=project_domain,
        pages=_join_or_tbc(pages_items),
        features=_join_or_tbc(feature_items),
        designPreferences=_join_or_tbc(design_items),
        timeline=_join_or_tbc(timeline_items),
        contentResponsibilities=_join_or_tbc(content_items),
    )

    return ProjectAnalysisResponse(
        projectDomain=project_domain,
        confirmed=confirmed,
        unclear=unclear,
        missing=missing,
        questions=questions,
        brief=brief,
        deliverables=deliverables,
    )
