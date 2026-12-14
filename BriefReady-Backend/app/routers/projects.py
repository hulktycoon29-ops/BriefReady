"""Saved projects, version history, actuals persistence, and historical calibration."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Project, ProjectActual, ProjectVersion, ScopeChangeProposal, User
from .auth import get_current_user

router = APIRouter(prefix="/api/projects", tags=["projects"])

MIN_HISTORY_FOR_CALIBRATION = 2


class SaveProjectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=2, max_length=300)
    originalRequest: str = Field(min_length=10, max_length=15000)
    sourceLanguage: str = "en"
    normalizedRequest: str = ""
    analysis: dict[str, Any]
    brief: dict[str, Any]
    deliverables: list[Any] = Field(default_factory=list)
    plan: Optional[dict[str, Any]] = None
    baseline: Optional[dict[str, Any]] = None
    status: str = "draft"


class UpdateProjectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=2, max_length=300)
    analysis: Optional[dict[str, Any]] = None
    brief: Optional[dict[str, Any]] = None
    deliverables: Optional[list[Any]] = None
    plan: Optional[dict[str, Any]] = None
    baseline: Optional[dict[str, Any]] = None
    status: Optional[str] = None
    versionSummary: Optional[str] = Field(default=None, max_length=500)


class SaveActualRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    projectDomain: str = "General"
    estimatedMinHours: float = Field(gt=0)
    estimatedMaxHours: float = Field(gt=0)
    actualHours: float = Field(gt=0)
    estimatedMinDays: float = Field(gt=0)
    estimatedMaxDays: float = Field(gt=0)
    actualDays: float = Field(gt=0)
    currency: str = "USD"
    estimatedMinCost: Optional[float] = None
    estimatedMaxCost: Optional[float] = None
    actualCost: Optional[float] = None
    scopeChanged: bool = False
    varianceReason: str = ""


def _serialize_project(p: Project) -> dict[str, Any]:
    return {
        "id": p.id,
        "title": p.title,
        "originalRequest": p.original_request,
        "sourceLanguage": p.source_language,
        "normalizedRequest": p.normalized_request,
        "analysis": json.loads(p.analysis_json),
        "brief": json.loads(p.brief_json),
        "deliverables": json.loads(p.deliverables_json),
        "plan": json.loads(p.plan_json) if p.plan_json else None,
        "baseline": json.loads(p.baseline_json) if p.baseline_json else None,
        "status": p.status,
        "currentVersion": p.current_version,
        "createdAt": p.created_at.isoformat(),
        "updatedAt": p.updated_at.isoformat(),
    }


def _get_owned_project(project_id: str, user: User, db: Session) -> Project:
    proj = db.query(Project).filter(Project.id == project_id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")
    if proj.owner_id != user.id:
        raise HTTPException(status_code=403, detail="You do not have access to this project.")
    return proj


@router.get("")
def list_projects(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (
        db.query(Project)
        .filter(Project.owner_id == user.id)
        .order_by(Project.updated_at.desc())
        .all()
    )
    return {
        "projects": [
            {
                "id": p.id,
                "title": p.title,
                "status": p.status,
                "currentVersion": p.current_version,
                "sourceLanguage": p.source_language,
                "createdAt": p.created_at.isoformat(),
                "updatedAt": p.updated_at.isoformat(),
            }
            for p in rows
        ]
    }


@router.post("", status_code=201)
def create_project(
    body: SaveProjectRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = Project(
        owner_id=user.id,
        title=body.title.strip(),
        original_request=body.originalRequest,
        source_language=body.sourceLanguage,
        normalized_request=body.normalizedRequest,
        analysis_json=json.dumps(body.analysis),
        brief_json=json.dumps(body.brief),
        deliverables_json=json.dumps(body.deliverables),
        plan_json=json.dumps(body.plan) if body.plan else None,
        baseline_json=json.dumps(body.baseline) if body.baseline else None,
        status=body.status,
        current_version=1,
    )
    db.add(proj)
    db.flush()

    db.add(
        ProjectVersion(
            project_id=proj.id,
            version_number=1,
            summary="Initial saved project",
            snapshot_json=json.dumps(
                {
                    "analysis": body.analysis,
                    "brief": body.brief,
                    "deliverables": body.deliverables,
                    "plan": body.plan,
                }
            ),
        )
    )
    db.commit()
    db.refresh(proj)
    return _serialize_project(proj)


@router.get("/historical-calibration")
def get_historical_calibration(
    domain: str = "General",
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Compute transparent historical calibration factor from the user's completed projects."""
    records = (
        db.query(ProjectActual)
        .filter(ProjectActual.owner_id == user.id)
        .order_by(ProjectActual.completed_at.desc())
        .all()
    )
    domain_records = [
        r for r in records if r.project_domain.lower() == domain.lower()
    ]
    comparable = domain_records if len(domain_records) >= MIN_HISTORY_FOR_CALIBRATION else records

    if len(comparable) < MIN_HISTORY_FOR_CALIBRATION:
        return {
            "available": False,
            "sampleCount": len(comparable),
            "multiplier": 1.0,
            "message": (
                f"Historical calibration unavailable ({len(comparable)}/{MIN_HISTORY_FOR_CALIBRATION} "
                "completed projects recorded). Using standard estimation."
            ),
        }

    ratios = []
    for r in comparable:
        est_mid = (r.estimated_min_hours + r.estimated_max_hours) / 2.0
        if est_mid > 0:
            ratios.append(r.actual_hours / est_mid)

    avg_multiplier = round(sum(ratios) / len(ratios), 2) if ratios else 1.0
    # Clamp to a safe reasonable band [0.7, 1.8]
    avg_multiplier = max(0.7, min(1.8, avg_multiplier))

    return {
        "available": True,
        "sampleCount": len(comparable),
        "multiplier": avg_multiplier,
        "message": (
            f"Calibrated from {len(comparable)} completed project(s) "
            f"(average actual/estimated effort ratio: {avg_multiplier}x)."
        ),
    }


@router.get("/{project_id}")
def get_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = _get_owned_project(project_id, user, db)
    return _serialize_project(proj)


@router.patch("/{project_id}")
def update_project(
    project_id: str,
    body: UpdateProjectRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = _get_owned_project(project_id, user, db)

    if body.title is not None:
        proj.title = body.title.strip()
    if body.analysis is not None:
        proj.analysis_json = json.dumps(body.analysis)
    if body.brief is not None:
        proj.brief_json = json.dumps(body.brief)
    if body.deliverables is not None:
        proj.deliverables_json = json.dumps(body.deliverables)
    if body.plan is not None:
        proj.plan_json = json.dumps(body.plan)
    if body.baseline is not None:
        proj.baseline_json = json.dumps(body.baseline)
    if body.status is not None:
        proj.status = body.status

    if body.versionSummary:
        proj.current_version += 1
        db.add(
            ProjectVersion(
                project_id=proj.id,
                version_number=proj.current_version,
                summary=body.versionSummary,
                snapshot_json=json.dumps(
                    {
                        "analysis": json.loads(proj.analysis_json),
                        "brief": json.loads(proj.brief_json),
                        "deliverables": json.loads(proj.deliverables_json),
                        "plan": json.loads(proj.plan_json) if proj.plan_json else None,
                    }
                ),
            )
        )

    db.commit()
    db.refresh(proj)
    return _serialize_project(proj)


@router.delete("/{project_id}")
def delete_project(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = _get_owned_project(project_id, user, db)
    db.delete(proj)
    db.commit()
    return {"status": "deleted", "id": project_id}


@router.get("/{project_id}/versions")
def list_versions(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = _get_owned_project(project_id, user, db)
    versions = (
        db.query(ProjectVersion)
        .filter(ProjectVersion.project_id == proj.id)
        .order_by(ProjectVersion.version_number.desc())
        .all()
    )
    return {
        "versions": [
            {
                "id": v.id,
                "versionNumber": v.version_number,
                "summary": v.summary,
                "createdAt": v.created_at.isoformat(),
            }
            for v in versions
        ]
    }


@router.get("/{project_id}/actuals")
def list_project_actuals(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = _get_owned_project(project_id, user, db)
    rows = (
        db.query(ProjectActual)
        .filter(ProjectActual.project_id == proj.id)
        .order_by(ProjectActual.completed_at.desc())
        .all()
    )
    return {
        "actuals": [
            {
                "id": r.id,
                "projectDomain": r.project_domain,
                "estimatedMinHours": r.estimated_min_hours,
                "estimatedMaxHours": r.estimated_max_hours,
                "actualHours": r.actual_hours,
                "estimatedMinDays": r.estimated_min_days,
                "estimatedMaxDays": r.estimated_max_days,
                "actualDays": r.actual_days,
                "currency": r.currency,
                "estimatedMinCost": r.estimated_min_cost,
                "estimatedMaxCost": r.estimated_max_cost,
                "actualCost": r.actual_cost,
                "scopeChanged": r.scope_changed,
                "varianceReason": r.variance_reason,
                "completedAt": r.completed_at.isoformat(),
            }
            for r in rows
        ]
    }


@router.post("/{project_id}/actuals", status_code=201)
def save_project_actual(
    project_id: str,
    body: SaveActualRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = _get_owned_project(project_id, user, db)
    rec = ProjectActual(
        project_id=proj.id,
        owner_id=user.id,
        project_domain=body.projectDomain,
        estimated_min_hours=body.estimatedMinHours,
        estimated_max_hours=body.estimatedMaxHours,
        actual_hours=body.actualHours,
        estimated_min_days=body.estimatedMinDays,
        estimated_max_days=body.estimatedMaxDays,
        actual_days=body.actualDays,
        currency=body.currency,
        estimated_min_cost=body.estimatedMinCost,
        estimated_max_cost=body.estimatedMaxCost,
        actual_cost=body.actualCost,
        scope_changed=body.scopeChanged,
        variance_reason=body.varianceReason.strip(),
    )
    db.add(rec)
    db.flush()
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "projectDomain": rec.project_domain,
        "estimatedMinHours": rec.estimated_min_hours,
        "estimatedMaxHours": rec.estimated_max_hours,
        "actualHours": rec.actual_hours,
        "estimatedMinDays": rec.estimated_min_days,
        "estimatedMaxDays": rec.estimated_max_days,
        "actualDays": rec.actual_days,
        "currency": rec.currency,
        "estimatedMinCost": rec.estimated_min_cost,
        "estimatedMaxCost": rec.estimated_max_cost,
        "actualCost": rec.actual_cost,
        "scopeChanged": rec.scope_changed,
        "varianceReason": rec.variance_reason,
        "completedAt": rec.completed_at.isoformat(),
    }


class ScopeDecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    requestSnippet: str = Field(min_length=1, max_length=2000)
    classification: str = Field(min_length=2, max_length=64)
    reason: str = ""
    likelyImpact: str = ""
    decision: Literal["accepted", "rejected", "clarify", "deferred"]


@router.get("/{project_id}/scope-decisions")
def list_scope_decisions(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = _get_owned_project(project_id, user, db)
    rows = (
        db.query(ScopeChangeProposal)
        .filter(ScopeChangeProposal.project_id == proj.id)
        .order_by(ScopeChangeProposal.created_at.desc())
        .all()
    )
    return {
        "decisions": [
            {
                "id": r.id,
                "requestSnippet": r.request_snippet,
                "classification": r.classification,
                "reason": r.reason,
                "likelyImpact": r.likely_impact,
                "decision": r.decision,
                "decidedAt": r.decided_at.isoformat() if r.decided_at else None,
            }
            for r in rows
        ]
    }


@router.post("/{project_id}/scope-decisions", status_code=201)
def record_scope_decision(
    project_id: str,
    body: ScopeDecisionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = _get_owned_project(project_id, user, db)
    now = datetime.now(timezone.utc)
    rec = ScopeChangeProposal(
        project_id=proj.id,
        owner_id=user.id,
        request_snippet=body.requestSnippet.strip(),
        classification=body.classification,
        reason=body.reason.strip(),
        likely_impact=body.likelyImpact.strip(),
        decision=body.decision,
        decided_at=now,
    )
    db.add(rec)
    db.flush()

    if body.decision == "accepted":
        if proj.plan_json:
            plan_data = json.loads(proj.plan_json)
            milestones = plan_data.get("milestones", [])
            new_task = {
                "id": f"task_scope_{rec.id[:8]}",
                "title": f"Scope Addition: {body.requestSnippet[:80]}",
                "description": body.likelyImpact or body.reason or "Accepted scope change.",
                "linkedRequirements": ["Accepted Scope Change"],
                "completionCriteria": "Completed and verified against accepted change request.",
                "dependencies": [],
                "effort": {"minHours": 4.0, "maxHours": 8.0},
                "duration": {"minDays": 0.7, "maxDays": 1.3},
                "cost": {"minCost": None, "maxCost": None, "currency": plan_data.get("rateConfig", {}).get("currency", "USD"), "rateBasis": None, "note": None},
                "assumptions": ["Added from accepted scope change"],
                "confidence": "medium",
                "isOptionalSuggestion": False,
                "status": "pending",
            }
            if milestones:
                milestones[-1].setdefault("tasks", []).append(new_task)
            else:
                milestones.append({
                    "id": f"ms_scope_{rec.id[:8]}",
                    "title": "Approved Scope Additions",
                    "purpose": "Deliver accepted scope changes",
                    "description": "Tasks added after baseline approval.",
                    "order": 1,
                    "dependencies": [],
                    "tasks": [new_task],
                    "effort": {"minHours": 4.0, "maxHours": 8.0},
                    "duration": {"minDays": 0.7, "maxDays": 1.3},
                    "cost": {"minCost": None, "maxCost": None, "currency": "USD", "rateBasis": None, "note": None},
                    "assumptions": [],
                    "risks": [],
                    "status": "pending",
                })
            # Recalculate totals
            tot_min_h = sum(t.get("effort", {}).get("minHours", 0) for m in milestones for t in m.get("tasks", []))
            tot_max_h = sum(t.get("effort", {}).get("maxHours", 0) for m in milestones for t in m.get("tasks", []))
            plan_data["totalEffort"] = {"minHours": round(tot_min_h, 1), "maxHours": round(tot_max_h, 1)}
            plan_data["totalDuration"] = {"minDays": round(tot_min_h / 6.0, 1), "maxDays": round(tot_max_h / 6.0, 1)}
            plan_data["version"] = int(plan_data.get("version", 1)) + 1
            plan_data["updatedAt"] = now.isoformat()
            proj.plan_json = json.dumps(plan_data)
            proj.baseline_json = proj.plan_json

        proj.current_version += 1
        db.add(
            ProjectVersion(
                project_id=proj.id,
                version_number=proj.current_version,
                summary=f"Accepted scope change: {body.requestSnippet[:100]}",
                snapshot_json=json.dumps(
                    {
                        "analysis": json.loads(proj.analysis_json),
                        "brief": json.loads(proj.brief_json),
                        "deliverables": json.loads(proj.deliverables_json),
                        "plan": json.loads(proj.plan_json) if proj.plan_json else None,
                    }
                ),
            )
        )

    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "requestSnippet": rec.request_snippet,
        "classification": rec.classification,
        "decision": rec.decision,
        "decidedAt": rec.decided_at.isoformat() if rec.decided_at else None,
        "currentVersion": proj.current_version,
    }
