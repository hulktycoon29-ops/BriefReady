export type ConfidenceLevel = "higher" | "medium" | "lower";
export type PlanStatus = "draft" | "approved" | "archived";
export type RateUnit = "hourly" | "daily";
export type ScopeClassification =
  | "already_included"
  | "potential_scope_change"
  | "needs_clarification"
  | "not_enough_information";
export type ScopeDecision = "pending" | "accepted" | "rejected" | "clarify" | "deferred";

export interface RateConfig {
  rate: number | null;
  unit: RateUnit;
  currency: string;
}

export interface EffortRange {
  minHours: number;
  maxHours: number;
}

export interface DurationRange {
  minDays: number;
  maxDays: number;
}

export interface CostRange {
  minCost: number | null;
  maxCost: number | null;
  currency: string;
  rateBasis?: string | null;
  note?: string | null;
}

export interface PlanTask {
  id: string;
  title: string;
  description: string;
  linkedRequirements: string[];
  completionCriteria: string;
  dependencies: string[];
  effort: EffortRange;
  duration: DurationRange;
  cost: CostRange;
  assumptions: string[];
  confidence: ConfidenceLevel;
  isOptionalSuggestion: boolean;
  status: "pending" | "in_progress" | "done";
}

export interface Milestone {
  id: string;
  title: string;
  purpose: string;
  description: string;
  order: number;
  dependencies: string[];
  tasks: PlanTask[];
  effort: EffortRange;
  duration: DurationRange;
  cost: CostRange;
  assumptions: string[];
  risks: string[];
  status: "pending" | "in_progress" | "done";
}

export interface ProjectPlan {
  id: string;
  version: number;
  status: PlanStatus;
  rateConfig: RateConfig;
  milestones: Milestone[];
  totalEffort: EffortRange;
  totalDuration: DurationRange;
  totalCost: CostRange;
  durationNote: string;
  excludedCosts: string[];
  assumptions: string[];
  confidence: ConfidenceLevel;
  confidenceReason: string;
  calibrationApplied?: boolean;
  calibrationNote?: string | null;
  createdAt: string;
  updatedAt: string;
}

export interface PlanGeneratePayload {
  projectTitle: string;
  projectDomain: string;
  confirmedRequirements: string[];
  deliverables: string[];
  timeline?: string;
  constraints?: string[];
  rateConfig: RateConfig;
  calibrationMultiplier?: number;
  calibrationSampleCount?: number;
}

export interface ScopeCheckPayload {
  newRequest: string;
  confirmedRequirements: string[];
  deliverables: string[];
  milestoneTitles: string[];
  taskTitles: string[];
}

export interface ScopeChangeItem {
  id: string;
  requestSnippet: string;
  classification: ScopeClassification;
  relatedRequirement?: string | null;
  reason: string;
  likelyImpact: string;
  clarificationQuestions: string[];
  decision: ScopeDecision;
}

export interface ScopeCheckResponse {
  items: ScopeChangeItem[];
  checkedAt: string;
}

export interface ProjectActualRecord {
  id: string;
  projectTitle: string;
  projectDomain: string;
  estimatedMinHours: number;
  estimatedMaxHours: number;
  actualHours: number;
  estimatedMinDays: number;
  estimatedMaxDays: number;
  actualDays: number;
  currency: string;
  estimatedMinCost: number | null;
  estimatedMaxCost: number | null;
  actualCost: number | null;
  scopeChanged: boolean;
  varianceReason: string;
  completedAt: string;
}
