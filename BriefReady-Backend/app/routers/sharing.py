"""Secure client sharing and collaboration routes."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ..ai_bridge import AIBridge
from ..config import get_settings
from ..database import get_db
from ..models import Project, ProjectVersion, ShareLink, User
from .auth import get_current_user

router = APIRouter(tags=["sharing"])


def _hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class CreateShareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expiresInDays: int = Field(default=14, ge=1, le=90)


class ClientReplyItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    questionId: str
    question: str
    answer: str = Field(min_length=1, max_length=2000)


class ClientReplySubmitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    replies: list[ClientReplyItem] = Field(min_length=1)


def _get_valid_share(token: str, db: Session) -> tuple[ShareLink, Project]:
    token_hash = _hash_token(token)
    link = db.query(ShareLink).filter(ShareLink.token_hash == token_hash).first()
    if not link or link.is_revoked:
        raise HTTPException(status_code=404, detail="Share link is invalid or revoked.")

    expires_at = link.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=410, detail="Share link has expired.")

    proj = db.query(Project).filter(Project.id == link.project_id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Shared project not found.")
    return link, proj


@router.post("/api/projects/{project_id}/share", status_code=201)
def create_share_link(
    project_id: str,
    body: CreateShareRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = db.query(Project).filter(Project.id == project_id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")
    if proj.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Only the project owner can share this project.")

    raw_token = secrets.token_urlsafe(24)
    expires = datetime.now(timezone.utc) + timedelta(days=body.expiresInDays)
    link = ShareLink(
        project_id=proj.id,
        token_hash=_hash_token(raw_token),
        expires_at=expires,
    )
    db.add(link)
    db.commit()
    return {
        "token": raw_token,
        "expiresAt": expires.isoformat(),
    }


@router.delete("/api/projects/{project_id}/share")
def revoke_share_links(
    project_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    proj = db.query(Project).filter(Project.id == project_id).first()
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found.")
    if proj.owner_id != user.id:
        raise HTTPException(status_code=403, detail="Only the project owner can revoke share links.")

    db.query(ShareLink).filter(ShareLink.project_id == proj.id).update({"is_revoked": True})
    db.commit()
    return {"status": "revoked"}


@router.get("/api/share/{token}")
def get_shared_project(token: str, db: Session = Depends(get_db)):
    """Return only client-safe project details and open clarification questions."""
    _link, proj = _get_valid_share(token, db)
    analysis = json.loads(proj.analysis_json)
    return {
        "projectTitle": proj.title,
        "projectDomain": analysis.get("projectDomain", ""),
        "questions": analysis.get("questions", []),
        "confirmedCount": len(analysis.get("confirmed", [])),
        "unclearCount": len(analysis.get("unclear", [])),
        "missingCount": len(analysis.get("missing", [])),
        "currentVersion": proj.current_version,
    }


@router.post("/api/share/{token}/reply")
async def submit_client_reply(
    token: str,
    body: ClientReplySubmitRequest,
    db: Session = Depends(get_db),
):
    """Store client replies, re-run AI analysis, and record a new project version."""
    _link, proj = _get_valid_share(token, db)
    cfg = get_settings()
    bridge = AIBridge(cfg)
    if not bridge.is_ready:
        bridge.startup_load()

    now_iso = datetime.now(timezone.utc).isoformat()
    history_payload = [
        {
            "id": f"client_{idx}_{int(datetime.now(timezone.utc).timestamp())}",
            "questionId": r.questionId,
            "question": r.question,
            "answer": r.answer.strip(),
            "round": proj.current_version,
            "submittedAt": now_iso,
        }
        for idx, r in enumerate(body.replies)
    ]

    updated_analysis = await bridge.analyze_reply(proj.original_request, history_payload)
    analysis_dict = updated_analysis.model_dump()

    proj.analysis_json = json.dumps(analysis_dict)
    proj.brief_json = json.dumps(analysis_dict.get("brief", {}))
    proj.deliverables_json = json.dumps(analysis_dict.get("deliverables", []))
    proj.current_version += 1

    db.add(
        ProjectVersion(
            project_id=proj.id,
            version_number=proj.current_version,
            summary=f"Client answered {len(body.replies)} clarification question(s)",
            snapshot_json=json.dumps(
                {
                    "analysis": analysis_dict,
                    "brief": analysis_dict.get("brief", {}),
                    "deliverables": analysis_dict.get("deliverables", []),
                    "clientReplies": history_payload,
                }
            ),
        )
    )
    db.commit()

    return {
        "status": "updated",
        "currentVersion": proj.current_version,
        "remainingQuestions": analysis_dict.get("questions", []),
        "confirmedCount": len(analysis_dict.get("confirmed", [])),
    }
