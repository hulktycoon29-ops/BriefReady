"""Deterministic estimation math and AI-assisted planning/scope service."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any

from groq import Groq

from .config import Settings
from .planning_schemas import (
    ConfidenceLevel,
    CostRange,
    DurationRange,
    EffortRange,
    Milestone,
    PlanGenerateRequest,
    PlanTask,
    ProjectPlan,
    RateConfig,
    ScopeChangeItem,
    ScopeCheckRequest,
    ScopeCheckResponse,
)

HOURS_PER_WORKING_DAY = 6.0  # Assumes 6 focused engineering hours per working day


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


def calculate_cost_range(effort: EffortRange, rate_config: RateConfig) -> CostRange:
    """Deterministically compute cost range from effort hours and rate config."""
    if rate_config.rate is None or rate_config.rate <= 0:
        return CostRange(
            minCost=None,
            maxCost=None,
            currency=rate_config.currency,
            rateBasis=None,
            note="Not calculated — add your rate to estimate cost.",
        )

    hourly_rate = (
        rate_config.rate
        if rate_config.unit == "hourly"
        else rate_config.rate / HOURS_PER_WORKING_DAY
    )
    min_cost = round(effort.minHours * hourly_rate, 2)
    max_cost = round(effort.maxHours * hourly_rate, 2)
    basis = f"{rate_config.currency} {rate_config.rate:g}/{rate_config.unit}"
    return CostRange(
        minCost=min_cost,
        maxCost=max_cost,
        currency=rate_config.currency,
        rateBasis=basis,
        note=None,
    )


def recalculate_plan_totals(
    milestones: list[Milestone], rate_config: RateConfig
) -> tuple[list[Milestone], EffortRange, DurationRange, CostRange]:
    """Recalculate task, milestone, and project-level totals deterministically."""
    updated_milestones: list[Milestone] = []
    proj_min_h = 0.0
    proj_max_h = 0.0
    proj_min_d = 0.0
    proj_max_d = 0.0

    for m in milestones:
        updated_tasks: list[PlanTask] = []
        m_min_h = 0.0
        m_max_h = 0.0
        m_min_d = 0.0
        m_max_d = 0.0

        for t in m.tasks:
            min_h = max(0.5, float(t.effort.minHours))
            max_h = max(min_h, float(t.effort.maxHours))
            effort = EffortRange(minHours=round(min_h, 1), maxHours=round(max_h, 1))

            min_d = max(0.5, round(min_h / HOURS_PER_WORKING_DAY, 1))
            max_d = max(min_d, round(max_h / HOURS_PER_WORKING_DAY, 1))
            duration = DurationRange(minDays=min_d, maxDays=max_d)
            cost = calculate_cost_range(effort, rate_config)

            m_min_h += effort.minHours
            m_max_h += effort.maxHours
            m_min_d += duration.minDays
            m_max_d += duration.maxDays

            updated_tasks.append(
                t.model_copy(
                    update={"effort": effort, "duration": duration, "cost": cost}
                )
            )

        m_effort = EffortRange(minHours=round(m_min_h, 1), maxHours=round(m_max_h, 1))
        m_duration = DurationRange(minDays=round(m_min_d, 1), maxDays=round(m_max_d, 1))
        m_cost = calculate_cost_range(m_effort, rate_config)

        proj_min_h += m_effort.minHours
        proj_max_h += m_effort.maxHours
        proj_min_d += m_duration.minDays
        proj_max_d += m_duration.maxDays

        updated_milestones.append(
            m.model_copy(
                update={
                    "tasks": updated_tasks,
                    "effort": m_effort,
                    "duration": m_duration,
                    "cost": m_cost,
                }
            )
        )

    total_effort = EffortRange(minHours=round(proj_min_h, 1), maxHours=round(proj_max_h, 1))
    total_duration = DurationRange(minDays=round(proj_min_d, 1), maxDays=round(proj_max_d, 1))
    total_cost = calculate_cost_range(total_effort, rate_config)
    return updated_milestones, total_effort, total_duration, total_cost


def _extract_json(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()
    return json.loads(cleaned)


def generate_project_plan(
    req: PlanGenerateRequest, settings: Settings
) -> ProjectPlan:
    """Use Groq to propose milestones/tasks from confirmed requirements, then compute totals."""
    if not settings.groq_api_key or settings.groq_api_key == "your_groq_api_key_here":
        raise RuntimeError("GROQ_API_KEY is not configured.")

    client = Groq(api_key=settings.groq_api_key, timeout=settings.ai_timeout_seconds)

    system_prompt = (
        "You are a senior technical project planner. "
        "Break the confirmed project requirements into realistic milestones and specific, actionable tasks. "
        "NEVER invent unconfirmed features. Only reference the confirmed requirements and deliverables provided. "
        "Return STRICT JSON with this exact shape:\n"
        "{\n"
        '  "confidence": "higher" | "medium" | "lower",\n'
        '  "confidenceReason": "short explanation",\n'
        '  "assumptions": ["string"],\n'
        '  "milestones": [\n'
        "    {\n"
        '      "title": "string",\n'
        '      "purpose": "string",\n'
        '      "description": "string",\n'
        '      "assumptions": ["string"],\n'
        '      "risks": ["string"],\n'
        '      "tasks": [\n'
        "        {\n"
        '          "title": "string",\n'
        '          "description": "string",\n'
        '          "linkedRequirements": ["string"],\n'
        '          "completionCriteria": "string",\n'
        '          "minHours": number,\n'
        '          "maxHours": number,\n'
        '          "assumptions": ["string"],\n'
        '          "confidence": "higher" | "medium" | "lower",\n'
        '          "isOptionalSuggestion": boolean\n'
        "        }\n"
        "      ]\n"
        "    }\n"
        "  ]\n"
        "}"
    )

    user_payload = {
        "projectTitle": req.projectTitle,
        "projectDomain": req.projectDomain,
        "confirmedRequirements": req.confirmedRequirements,
        "deliverables": req.deliverables,
        "timeline": req.timeline or "Not provided",
        "constraints": req.constraints,
    }

    completion = client.chat.completions.create(
        model=settings.groq_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_payload)},
        ],
        temperature=0.2,
        response_format={"type": "json_object"},
    )

    raw_content = completion.choices[0].message.content or "{}"
    parsed = _extract_json(raw_content)

    raw_milestones = parsed.get("milestones", [])
    milestones: list[Milestone] = []
    for idx, rm in enumerate(raw_milestones):
        tasks: list[PlanTask] = []
        cal_mult = req.calibrationMultiplier if req.calibrationSampleCount >= 2 else 1.0
        for rt in rm.get("tasks", []):
            min_h = max(1.0, float(rt.get("minHours", 2.0)) * cal_mult)
            max_h = max(min_h, float(rt.get("maxHours", min_h * 1.5)) * cal_mult)
            conf: ConfidenceLevel = rt.get("confidence", "medium")
            if conf not in ("higher", "medium", "lower"):
                conf = "medium"

            tasks.append(
                PlanTask(
                    id=_new_id("task"),
                    title=str(rt.get("title", "Untitled Task")).strip(),
                    description=str(rt.get("description", "")).strip(),
                    linkedRequirements=[str(x) for x in rt.get("linkedRequirements", [])],
                    completionCriteria=str(rt.get("completionCriteria", "")).strip(),
                    dependencies=[],
                    effort=EffortRange(minHours=min_h, maxHours=max_h),
                    duration=DurationRange(minDays=1.0, maxDays=1.0),
                    cost=CostRange(currency=req.rateConfig.currency),
                    assumptions=[str(x) for x in rt.get("assumptions", [])],
                    confidence=conf,
                    isOptionalSuggestion=bool(rt.get("isOptionalSuggestion", False)),
                )
            )

        milestones.append(
            Milestone(
                id=_new_id("ms"),
                title=str(rm.get("title", f"Milestone {idx + 1}")).strip(),
                purpose=str(rm.get("purpose", "")).strip(),
                description=str(rm.get("description", "")).strip(),
                order=idx + 1,
                dependencies=[],
                tasks=tasks,
                effort=EffortRange(minHours=0, maxHours=0),
                duration=DurationRange(minDays=0, maxDays=0),
                cost=CostRange(currency=req.rateConfig.currency),
                assumptions=[str(x) for x in rm.get("assumptions", [])],
                risks=[str(x) for x in rm.get("risks", [])],
            )
        )

    milestones, total_effort, total_duration, total_cost = recalculate_plan_totals(
        milestones, req.rateConfig
    )

    plan_conf: ConfidenceLevel = parsed.get("confidence", "medium")
    if plan_conf not in ("higher", "medium", "lower"):
        plan_conf = "medium"

    cal_applied = req.calibrationSampleCount >= 2 and req.calibrationMultiplier != 1.0
    cal_note = (
        f"Calibrated using {req.calibrationSampleCount} completed project(s) ({req.calibrationMultiplier}x effort multiplier)."
        if req.calibrationSampleCount >= 2
        else "Standard estimation used (insufficient historical data)."
    )

    now = _now_iso()
    return ProjectPlan(
        id=_new_id("plan"),
        version=1,
        status="draft",
        rateConfig=req.rateConfig,
        milestones=milestones,
        totalEffort=total_effort,
        totalDuration=total_duration,
        totalCost=total_cost,
        durationNote=(
            f"Rough sequential sum assuming {HOURS_PER_WORKING_DAY:g} focused hours/day "
            "(excludes client review cycles and external approvals unless noted)."
        ),
        excludedCosts=[
            "Third-party licenses & API fees",
            "Hosting & infrastructure",
            "Taxes & payment processing fees",
        ],
        assumptions=[str(x) for x in parsed.get("assumptions", [])],
        confidence=plan_conf,
        confidenceReason=str(
            parsed.get(
                "confidenceReason",
                "Based on confirmed requirements; missing details widen the range.",
            )
        ),
        calibrationApplied=cal_applied,
        calibrationNote=cal_note,
        createdAt=now,
        updatedAt=now,
    )


def check_scope_change(
    req: ScopeCheckRequest, settings: Settings
) -> ScopeCheckResponse:
    """Compare a new client request against the approved baseline scope."""
    if not settings.groq_api_key or settings.groq_api_key == "your_groq_api_key_here":
        raise RuntimeError("GROQ_API_KEY is not configured.")

    client = Groq(api_key=settings.groq_api_key, timeout=settings.ai_timeout_seconds)

    system_prompt = (
        "You are a neutral project scope analyst. Compare the incoming client request against the approved baseline scope. "
        "Classify each distinct item in the incoming request as one of:\n"
        '- "already_included": clearly covered by the agreed scope\n'
        '- "potential_scope_change": appears to add, expand, or alter work\n'
        '- "needs_clarification": cannot be confidently classified\n'
        '- "not_enough_information": insufficient context to compare\n'
        "Use neutral, non-accusatory language. Return STRICT JSON:\n"
        "{\n"
        '  "items": [\n'
        "    {\n"
        '      "requestSnippet": "short quote or faithful summary",\n'
        '      "classification": "already_included" | "potential_scope_change" | "needs_clarification" | "not_enough_information",\n'
        '      "relatedRequirement": "string or null",\n'
        '      "reason": "evidence-based explanation",\n'
        '      "likelyImpact": "likely impact on tasks/milestones",\n'
        '      "clarificationQuestions": ["string"]\n'
        "    }\n"
        "  ]\n"
        "}"
    )

    payload = {
        "newRequest": req.newRequest,
        "approvedBaseline": {
            "confirmedRequirements": req.confirmedRequirements,
            "deliverables": req.deliverables,
            "milestones": req.milestoneTitles,
            "tasks": req.taskTitles,
        },
    }

    completion = client.chat.completions.create(
        model=settings.groq_model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(payload)},
        ],
        temperature=0.2,
        response_format={"type": "json_object"},
    )

    raw_content = completion.choices[0].message.content or "{}"
    parsed = _extract_json(raw_content)

    items: list[ScopeChangeItem] = []
    valid_classes = {
        "already_included",
        "potential_scope_change",
        "needs_clarification",
        "not_enough_information",
    }
    for raw in parsed.get("items", []):
        cls = raw.get("classification", "needs_clarification")
        if cls not in valid_classes:
            cls = "needs_clarification"
        items.append(
            ScopeChangeItem(
                id=_new_id("scope"),
                requestSnippet=str(raw.get("requestSnippet", "")).strip(),
                classification=cls,
                relatedRequirement=raw.get("relatedRequirement"),
                reason=str(raw.get("reason", "")).strip(),
                likelyImpact=str(raw.get("likelyImpact", "")).strip(),
                clarificationQuestions=[
                    str(q) for q in raw.get("clarificationQuestions", [])
                ],
                decision="pending",
            )
        )

    return ScopeCheckResponse(items=items, checkedAt=_now_iso())
