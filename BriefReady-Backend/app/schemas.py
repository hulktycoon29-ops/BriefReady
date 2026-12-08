"""Strict Pydantic request and response schemas matching frontend TypeScript contracts."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class ConfirmedRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    supportingPhrase: str
    sourceLabel: Optional[str] = None


class UnclearRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    supportingPhrase: str
    reason: str


class MissingRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    explanation: str


class ClarificationQuestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    question: str
    priority: Optional[int] = None
    category: Optional[str] = None
    placeholder: Optional[str] = None


class EditableBrief(BaseModel):
    model_config = ConfigDict(extra="forbid")

    projectOverview: str
    projectDomain: str
    pages: str
    features: str
    designPreferences: str
    timeline: str
    contentResponsibilities: str


class ProjectAnalysisResponse(BaseModel):
    """Exact response shape matching `src/types/results.ts`."""

    model_config = ConfigDict(extra="forbid")

    projectDomain: str
    confirmed: list[ConfirmedRequirement]
    unclear: list[UnclearRequirement]
    missing: list[MissingRequirement]
    questions: list[ClarificationQuestion]
    brief: EditableBrief
    deliverables: list[str]


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    originalRequest: str = Field(..., min_length=1, max_length=10000)


class ConversationEntryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(..., min_length=1, max_length=128)
    questionId: str = Field(..., min_length=1, max_length=64)
    question: str = Field(..., min_length=1, max_length=1000)
    answer: str = Field(..., min_length=1, max_length=1500)
    round: int = Field(..., ge=1, le=50)
    submittedAt: str = Field(..., min_length=1, max_length=128)


class AnalyzeReplyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    originalRequest: str = Field(..., min_length=1, max_length=10000)
    history: list[ConversationEntryInput] = Field(..., min_length=1, max_length=40)


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "degraded"]
    aiReady: bool
    modelLoaded: bool


class ErrorResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    error: str
    code: str
