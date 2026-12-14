"""Pydantic v2 schemas for AI Project Planning, Estimation & Scope Management."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


ConfidenceLevel = Literal["higher", "medium", "lower"]
PlanStatus = Literal["draft", "approved", "archived"]
RateUnit = Literal["hourly", "daily"]
ScopeClassification = Literal[
    "already_included",
    "potential_scope_change",
    "needs_clarification",
    "not_enough_information",
]
ScopeDecision = Literal["pending", "accepted", "rejected", "clarify", "deferred"]


class RateConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rate: Optional[float] = Field(default=None, gt=0)
    unit: RateUnit = "hourly"
    currency: str = Field(default="USD", min_length=3, max_length=6)


class EffortRange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minHours: float = Field(ge=0)
    maxHours: float = Field(ge=0)


class DurationRange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minDays: float = Field(ge=0)
    maxDays: float = Field(ge=0)


class CostRange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minCost: Optional[float] = None
    maxCost: Optional[float] = None
    currency: str = "USD"
    rateBasis: Optional[str] = None
    note: Optional[str] = None


class PlanTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    description: str
    linkedRequirements: list[str] = Field(default_factory=list)
    completionCriteria: str = ""
    dependencies: list[str] = Field(default_factory=list)
    effort: EffortRange
    duration: DurationRange
    cost: CostRange
    assumptions: list[str] = Field(default_factory=list)
    confidence: ConfidenceLevel = "medium"
    isOptionalSuggestion: bool = False
    status: Literal["pending", "in_progress", "done"] = "pending"


class Milestone(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    title: str
    purpose: str
    description: str
    order: int
    dependencies: list[str] = Field(default_factory=list)
    tasks: list[PlanTask] = Field(default_factory=list)
    effort: EffortRange
    duration: DurationRange
    cost: CostRange
    assumptions: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    status: Literal["pending", "in_progress", "done"] = "pending"


class ProjectPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    version: int = 1
    status: PlanStatus = "draft"
    rateConfig: RateConfig = Field(default_factory=RateConfig)
    milestones: list[Milestone] = Field(default_factory=list)
    totalEffort: EffortRange
    totalDuration: DurationRange
    totalCost: CostRange
    durationNote: str
    excludedCosts: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    confidence: ConfidenceLevel = "medium"
    confidenceReason: str = ""
    calibrationApplied: bool = False
    calibrationNote: Optional[str] = None
    createdAt: str
    updatedAt: str


class PlanGenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    projectTitle: str = Field(min_length=2, max_length=300)
    projectDomain: str = Field(min_length=2, max_length=120)
    confirmedRequirements: list[str] = Field(min_length=1)
    deliverables: list[str] = Field(default_factory=list)
    timeline: Optional[str] = None
    constraints: list[str] = Field(default_factory=list)
    rateConfig: RateConfig = Field(default_factory=RateConfig)
    calibrationMultiplier: float = Field(default=1.0, ge=0.5, le=2.5)
    calibrationSampleCount: int = Field(default=0, ge=0)


class ScopeCheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    newRequest: str = Field(min_length=10, max_length=5000)
    confirmedRequirements: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    milestoneTitles: list[str] = Field(default_factory=list)
    taskTitles: list[str] = Field(default_factory=list)


class ScopeChangeItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    requestSnippet: str
    classification: ScopeClassification
    relatedRequirement: Optional[str] = None
    reason: str
    likelyImpact: str
    clarificationQuestions: list[str] = Field(default_factory=list)
    decision: ScopeDecision = "pending"


class ScopeCheckResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[ScopeChangeItem] = Field(default_factory=list)
    checkedAt: str
