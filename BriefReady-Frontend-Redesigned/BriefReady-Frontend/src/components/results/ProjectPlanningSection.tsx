"use client";

import { useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Plus,
  RefreshCw,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { Button } from "@/components/ui/Button";
import { checkScopeChange, generateProjectPlan } from "@/lib/planningApi";
import {
  getHistoricalCalibration,
  listProjectActuals,
  listScopeDecisions,
  recordScopeDecision,
  saveProjectActuals,
  updateSavedProject,
  type HistoricalCalibration,
} from "@/lib/workspaceApi";
import type {
  CostRange,
  EffortRange,
  Milestone,
  PlanTask,
  ProjectActualRecord,
  ProjectPlan,
  RateConfig,
  ScopeChangeItem,
  ScopeDecision,
} from "@/types/planning";
import type { DeliverableItem, EditableBrief, ProjectAnalysisResponse } from "@/types/results";
import styles from "./ProjectPlanningSection.module.css";

interface ProjectPlanningSectionProps {
  projectId?: string | null;
  initialPlan?: ProjectPlan | null;
  initialBaseline?: ProjectPlan | null;
  analysis: ProjectAnalysisResponse;
  brief: EditableBrief;
  deliverables: DeliverableItem[];
}

const ACTUALS_STORAGE_KEY = "briefready_project_actuals";
const HOURS_PER_DAY = 6;

function computeCost(effort: EffortRange, rateCfg: RateConfig): CostRange {
  if (!rateCfg.rate || rateCfg.rate <= 0) {
    return {
      minCost: null,
      maxCost: null,
      currency: rateCfg.currency,
      rateBasis: null,
      note: "Not calculated — add your rate to estimate cost.",
    };
  }
  const hourly = rateCfg.unit === "hourly" ? rateCfg.rate : rateCfg.rate / HOURS_PER_DAY;
  return {
    minCost: Math.round(effort.minHours * hourly),
    maxCost: Math.round(effort.maxHours * hourly),
    currency: rateCfg.currency,
    rateBasis: `${rateCfg.currency} ${rateCfg.rate}/${rateCfg.unit}`,
    note: null,
  };
}

function formatCost(cost: CostRange): string {
  if (cost.minCost === null || cost.maxCost === null) {
    return cost.note || "Not calculated — add your rate to estimate cost.";
  }
  return `${cost.currency} ${cost.minCost.toLocaleString()} – ${cost.maxCost.toLocaleString()}`;
}

function recalculatePlan(plan: ProjectPlan, rateCfg: RateConfig): ProjectPlan {
  let projMinH = 0;
  let projMaxH = 0;
  let projMinD = 0;
  let projMaxD = 0;

  const milestones: Milestone[] = plan.milestones.map((m) => {
    let mMinH = 0;
    let mMaxH = 0;
    let mMinD = 0;
    let mMaxD = 0;

    const tasks: PlanTask[] = m.tasks.map((t) => {
      const minH = Math.max(0.5, t.effort.minHours);
      const maxH = Math.max(minH, t.effort.maxHours);
      const effort = { minHours: minH, maxHours: maxH };
      const duration = {
        minDays: Math.max(0.5, Math.round((minH / HOURS_PER_DAY) * 10) / 10),
        maxDays: Math.max(0.5, Math.round((maxH / HOURS_PER_DAY) * 10) / 10),
      };
      const cost = computeCost(effort, rateCfg);
      mMinH += effort.minHours;
      mMaxH += effort.maxHours;
      mMinD += duration.minDays;
      mMaxD += duration.maxDays;
      return { ...t, effort, duration, cost };
    });

    const mEffort = { minHours: Math.round(mMinH * 10) / 10, maxHours: Math.round(mMaxH * 10) / 10 };
    const mDuration = { minDays: Math.round(mMinD * 10) / 10, maxDays: Math.round(mMaxD * 10) / 10 };
    projMinH += mEffort.minHours;
    projMaxH += mEffort.maxHours;
    projMinD += mDuration.minDays;
    projMaxD += mDuration.maxDays;

    return {
      ...m,
      tasks,
      effort: mEffort,
      duration: mDuration,
      cost: computeCost(mEffort, rateCfg),
    };
  });

  const totalEffort = { minHours: Math.round(projMinH * 10) / 10, maxHours: Math.round(projMaxH * 10) / 10 };
  const totalDuration = { minDays: Math.round(projMinD * 10) / 10, maxDays: Math.round(projMaxD * 10) / 10 };

  return {
    ...plan,
    rateConfig: rateCfg,
    milestones,
    totalEffort,
    totalDuration,
    totalCost: computeCost(totalEffort, rateCfg),
    updatedAt: new Date().toISOString(),
  };
}

export function ProjectPlanningSection({
  projectId = null,
  initialPlan = null,
  initialBaseline = null,
  analysis,
  brief,
  deliverables,
}: ProjectPlanningSectionProps) {
  const [calibration, setCalibration] = useState<HistoricalCalibration | null>(null);
  const [requirementsConfirmed, setRequirementsConfirmed] = useState(
    Boolean(initialPlan || initialBaseline)
  );
  const [rateConfig, setRateConfig] = useState<RateConfig>(
    initialPlan?.rateConfig ?? {
      rate: null,
      unit: "hourly",
      currency: "USD",
    }
  );

  const [plan, setPlan] = useState<ProjectPlan | null>(initialPlan);
  const [baseline, setBaseline] = useState<ProjectPlan | null>(initialBaseline);
  const [hasEdits, setHasEdits] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [planError, setPlanError] = useState<string | null>(null);
  const [expandedMilestones, setExpandedMilestones] = useState<Record<string, boolean>>({});

  // Scope check state
  const [newClientRequest, setNewClientRequest] = useState("");
  const [isCheckingScope, setIsCheckingScope] = useState(false);
  const [scopeError, setScopeError] = useState<string | null>(null);
  const [scopeItems, setScopeItems] = useState<ScopeChangeItem[]>([]);

  // Completed project actuals state
  const [actualHours, setActualHours] = useState("");
  const [actualDays, setActualDays] = useState("");
  const [actualCost, setActualCost] = useState("");
  const [scopeChanged, setScopeChanged] = useState(false);
  const [varianceReason, setVarianceReason] = useState("");
  const [savedActuals, setSavedActuals] = useState<ProjectActualRecord[]>([]);

  useEffect(() => {
    void getHistoricalCalibration(analysis.projectDomain || "General").then((cal) => {
      if (cal) setCalibration(cal);
    });
    if (projectId) {
      void listProjectActuals(projectId)
        .then((rows) => {
          setSavedActuals(
            rows.map((r) => ({
              id: r.id,
              projectTitle: brief.projectOverview.slice(0, 80) || "Completed Project",
              projectDomain: r.projectDomain,
              estimatedMinHours: r.estimatedMinHours,
              estimatedMaxHours: r.estimatedMaxHours,
              actualHours: r.actualHours,
              estimatedMinDays: r.estimatedMinDays,
              estimatedMaxDays: r.estimatedMaxDays,
              actualDays: r.actualDays,
              currency: r.currency,
              estimatedMinCost: r.estimatedMinCost,
              estimatedMaxCost: r.estimatedMaxCost,
              actualCost: r.actualCost,
              scopeChanged: r.scopeChanged,
              varianceReason: r.varianceReason,
              completedAt: r.completedAt,
            }))
          );
        })
        .catch(() => {});
      void listScopeDecisions(projectId)
        .then((rows) => {
          setScopeItems(
            rows.map((d) => ({
              id: d.id,
              requestSnippet: d.requestSnippet,
              classification: d.classification as ScopeChangeItem["classification"],
              reason: d.reason,
              likelyImpact: d.likelyImpact,
              clarificationQuestions: [],
              decision: d.decision as ScopeDecision,
            }))
          );
        })
        .catch(() => {});
    } else {
      try {
        const raw = localStorage.getItem(ACTUALS_STORAGE_KEY);
        if (raw) {
          const parsed = JSON.parse(raw) as ProjectActualRecord[];
          if (Array.isArray(parsed)) setSavedActuals(parsed);
        }
      } catch {
        // ignore storage errors
      }
    }
  }, [analysis.projectDomain, projectId, brief.projectOverview]);

  const confirmedList = useMemo(
    () => analysis.confirmed.map((c) => c.title),
    [analysis.confirmed]
  );

  const handleRateChange = (next: RateConfig) => {
    setRateConfig(next);
    if (plan) {
      setPlan(recalculatePlan(plan, next));
    }
  };

  const handleGeneratePlan = async () => {
    if (hasEdits && !window.confirm("Regenerating will replace your edited draft plan. Continue?")) {
      return;
    }
    setIsGenerating(true);
    setPlanError(null);
    try {
      const generated = await generateProjectPlan({
        projectTitle: brief.projectOverview.slice(0, 120) || "Confirmed Project",
        projectDomain: analysis.projectDomain || brief.projectDomain || "Software Project",
        confirmedRequirements: confirmedList,
        deliverables: deliverables.map((d) => d.label),
        timeline: brief.timeline,
        constraints: [],
        rateConfig,
        calibrationMultiplier: calibration?.available ? calibration.multiplier : 1.0,
        calibrationSampleCount: calibration?.sampleCount ?? 0,
      });
      setPlan(generated);
      setHasEdits(false);
      const expanded: Record<string, boolean> = {};
      generated.milestones.forEach((m) => {
        expanded[m.id] = true;
      });
      setExpandedMilestones(expanded);
    } catch (err) {
      setPlanError(err instanceof Error ? err.message : "Could not generate project plan.");
    } finally {
      setIsGenerating(false);
    }
  };

  const handleApprovePlan = () => {
    if (!plan) return;
    const approved: ProjectPlan = {
      ...plan,
      status: "approved",
      updatedAt: new Date().toISOString(),
    };
    setPlan(approved);
    setBaseline(structuredClone(approved));
    if (projectId) {
      void updateSavedProject(projectId, {
        plan: approved,
        baseline: approved,
        status: "approved",
        versionSummary: "Approved project plan & baseline",
      }).catch(() => {});
    }
  };

  const handleUpdateTaskTitle = (milestoneId: string, taskId: string, title: string) => {
    if (!plan || plan.status === "approved") return;
    setHasEdits(true);
    setPlan({
      ...plan,
      milestones: plan.milestones.map((m) =>
        m.id !== milestoneId
          ? m
          : {
              ...m,
              tasks: m.tasks.map((t) => (t.id === taskId ? { ...t, title } : t)),
            }
      ),
    });
  };

  const handleAddTask = (milestoneId: string) => {
    if (!plan || plan.status === "approved") return;
    setHasEdits(true);
    const newTask: PlanTask = {
      id: `task_${Date.now()}`,
      title: "New custom task",
      description: "Added during plan review.",
      linkedRequirements: [],
      completionCriteria: "",
      dependencies: [],
      effort: { minHours: 4, maxHours: 8 },
      duration: { minDays: 0.7, maxDays: 1.3 },
      cost: computeCost({ minHours: 4, maxHours: 8 }, rateConfig),
      assumptions: ["User-added task"],
      confidence: "medium",
      isOptionalSuggestion: false,
      status: "pending",
    };
    const nextPlan: ProjectPlan = {
      ...plan,
      milestones: plan.milestones.map((m) =>
        m.id === milestoneId ? { ...m, tasks: [...m.tasks, newTask] } : m
      ),
    };
    setPlan(recalculatePlan(nextPlan, rateConfig));
  };

  const handleRemoveTask = (milestoneId: string, taskId: string) => {
    if (!plan || plan.status === "approved") return;
    if (!window.confirm("Remove this task from the draft plan?")) return;
    setHasEdits(true);
    const nextPlan: ProjectPlan = {
      ...plan,
      milestones: plan.milestones.map((m) =>
        m.id === milestoneId
          ? { ...m, tasks: m.tasks.filter((t) => t.id !== taskId) }
          : m
      ),
    };
    setPlan(recalculatePlan(nextPlan, rateConfig));
  };

  const handleScopeCheck = async () => {
    if (!baseline || newClientRequest.trim().length < 10) return;
    setIsCheckingScope(true);
    setScopeError(null);
    try {
      const res = await checkScopeChange({
        newRequest: newClientRequest.trim(),
        confirmedRequirements: confirmedList,
        deliverables: deliverables.map((d) => d.label),
        milestoneTitles: baseline.milestones.map((m) => m.title),
        taskTitles: baseline.milestones.flatMap((m) => m.tasks.map((t) => t.title)),
      });
      setScopeItems(res.items);
    } catch (err) {
      setScopeError(err instanceof Error ? err.message : "Could not compare scope.");
    } finally {
      setIsCheckingScope(false);
    }
  };

  const handleScopeDecision = (id: string, decision: ScopeDecision) => {
    const target = scopeItems.find((i) => i.id === id);
    setScopeItems((prev) =>
      prev.map((item) => (item.id === id ? { ...item, decision } : item))
    );
    if (projectId && target && decision !== "pending") {
      void recordScopeDecision(projectId, {
        requestSnippet: target.requestSnippet,
        classification: target.classification,
        reason: target.reason,
        likelyImpact: target.likelyImpact,
        decision,
      }).catch(() => {});
    }
  };

  const handleSaveActuals = () => {
    if (!baseline) return;
    const hrs = Number(actualHours);
    const days = Number(actualDays);
    if (!hrs || hrs <= 0 || !days || days <= 0) return;

    const record: ProjectActualRecord = {
      id: `actual_${Date.now()}`,
      projectTitle: brief.projectOverview.slice(0, 80) || "Completed Project",
      projectDomain: analysis.projectDomain || "General",
      estimatedMinHours: baseline.totalEffort.minHours,
      estimatedMaxHours: baseline.totalEffort.maxHours,
      actualHours: hrs,
      estimatedMinDays: baseline.totalDuration.minDays,
      estimatedMaxDays: baseline.totalDuration.maxDays,
      actualDays: days,
      currency: baseline.rateConfig.currency,
      estimatedMinCost: baseline.totalCost.minCost,
      estimatedMaxCost: baseline.totalCost.maxCost,
      actualCost: actualCost ? Number(actualCost) : null,
      scopeChanged,
      varianceReason: varianceReason.trim(),
      completedAt: new Date().toISOString(),
    };

    const next = [record, ...savedActuals].slice(0, 20);
    setSavedActuals(next);
    if (projectId) {
      void saveProjectActuals(projectId, {
        projectDomain: record.projectDomain,
        estimatedMinHours: record.estimatedMinHours,
        estimatedMaxHours: record.estimatedMaxHours,
        actualHours: record.actualHours,
        estimatedMinDays: record.estimatedMinDays,
        estimatedMaxDays: record.estimatedMaxDays,
        actualDays: record.actualDays,
        currency: record.currency,
        estimatedMinCost: record.estimatedMinCost,
        estimatedMaxCost: record.estimatedMaxCost,
        actualCost: record.actualCost,
        scopeChanged: record.scopeChanged,
        varianceReason: record.varianceReason,
      }).catch(() => {});
    }
    try {
      localStorage.setItem(ACTUALS_STORAGE_KEY, JSON.stringify(next));
    } catch {
      // ignore storage errors
    }
    setActualHours("");
    setActualDays("");
    setActualCost("");
    setVarianceReason("");
  };

  return (
    <section className={styles.section} aria-labelledby="planning-heading">
      <div className={styles.card}>
        <div className={styles.header}>
          <div className={styles.titleGroup}>
            <h2 id="planning-heading" className={styles.title}>
              Project Planning, Estimation & Scope
            </h2>
            <p className={styles.subtitle}>
              Available after requirements are confirmed. Estimates are transparent ranges with disclosed assumptions.
            </p>
          </div>
          <span className={styles.statusPill}>
            {!requirementsConfirmed
              ? "Awaiting Confirmation"
              : plan?.status === "approved"
                ? "Baseline Approved"
                : plan
                  ? "Draft Plan"
                  : "Ready to Plan"}
          </span>
        </div>

        {!requirementsConfirmed ? (
          <div className={styles.gateBox}>
            <p className={styles.gateText}>
              {confirmedList.length === 0
                ? "No confirmed requirements are available yet. Resolve clarification questions above before generating a project plan."
                : `${confirmedList.length} confirmed requirement(s) ready. Confirm your requirements to unlock milestone planning, time/cost estimates, and scope monitoring.`}
            </p>
            {(analysis.unclear.length > 0 || analysis.missing.length > 0) && (
              <div className={styles.warnNote}>
                <AlertTriangle size={16} style={{ display: "inline", marginRight: 6 }} />
                {analysis.unclear.length} unclear and {analysis.missing.length} missing item(s) remain. Estimates will reflect this uncertainty.
              </div>
            )}
            <div>
              <Button
                variant="primary"
                disabled={confirmedList.length === 0}
                onClick={() => setRequirementsConfirmed(true)}
              >
                <CheckCircle2 size={17} aria-hidden="true" />
                <span>Confirm Requirements & Unlock Planning</span>
              </Button>
            </div>
          </div>
        ) : (
          <>
            <div className={styles.controlsRow}>
              <div className={styles.field}>
                <label className={styles.fieldLabel} htmlFor="rate-input">
                  Rate (optional)
                </label>
                <input
                  id="rate-input"
                  type="number"
                  min={1}
                  placeholder="e.g. 75"
                  className={styles.input}
                  value={rateConfig.rate ?? ""}
                  onChange={(e) =>
                    handleRateChange({
                      ...rateConfig,
                      rate: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                />
              </div>
              <div className={styles.field}>
                <label className={styles.fieldLabel} htmlFor="rate-unit">
                  Unit
                </label>
                <select
                  id="rate-unit"
                  className={styles.select}
                  value={rateConfig.unit}
                  onChange={(e) =>
                    handleRateChange({
                      ...rateConfig,
                      unit: e.target.value as "hourly" | "daily",
                    })
                  }
                >
                  <option value="hourly">Hourly</option>
                  <option value="daily">Daily (6h/day)</option>
                </select>
              </div>
              <div className={styles.field}>
                <label className={styles.fieldLabel} htmlFor="rate-currency">
                  Currency
                </label>
                <select
                  id="rate-currency"
                  className={styles.select}
                  value={rateConfig.currency}
                  onChange={(e) =>
                    handleRateChange({ ...rateConfig, currency: e.target.value })
                  }
                >
                  <option value="USD">USD</option>
                  <option value="EUR">EUR</option>
                  <option value="GBP">GBP</option>
                  <option value="INR">INR</option>
                </select>
              </div>

              <div className={styles.btnGroup} style={{ marginLeft: "auto" }}>
                <Button
                  variant="primary"
                  isLoading={isGenerating}
                  onClick={handleGeneratePlan}
                  disabled={plan?.status === "approved"}
                >
                  <RefreshCw size={16} aria-hidden="true" />
                  <span>{plan ? "Regenerate Draft" : "Generate Project Plan"}</span>
                </Button>
                {plan && plan.status === "draft" && (
                  <Button variant="secondary" onClick={handleApprovePlan}>
                    <ShieldCheck size={16} aria-hidden="true" />
                    <span>Approve Plan & Save Baseline</span>
                  </Button>
                )}
              </div>
            </div>

            {planError && <div className={styles.errorBox}>{planError}</div>}

            {plan && (
              <>
                <div className={styles.summaryGrid}>
                  <div className={styles.summaryTile}>
                    <span className={styles.summaryLabel}>Estimated Effort</span>
                    <span className={styles.summaryValue}>
                      {plan.totalEffort.minHours}–{plan.totalEffort.maxHours} hrs
                    </span>
                    <span className={styles.summarySub}>Person-hours across {plan.milestones.length} milestones</span>
                  </div>
                  <div className={styles.summaryTile}>
                    <span className={styles.summaryLabel}>Calendar Duration</span>
                    <span className={styles.summaryValue}>
                      {plan.totalDuration.minDays}–{plan.totalDuration.maxDays} days
                    </span>
                    <span className={styles.summarySub}>{plan.durationNote}</span>
                  </div>
                  <div className={styles.summaryTile}>
                    <span className={styles.summaryLabel}>Estimated Cost</span>
                    <span className={styles.summaryValue}>{formatCost(plan.totalCost)}</span>
                    <span className={styles.summarySub}>
                      Confidence: {plan.confidence} — {plan.confidenceReason}
                    </span>
                  </div>
                </div>

                {plan.assumptions.length > 0 && (
                  <div className={styles.assumptionsBox}>
                    <strong className={styles.fieldLabel}>Plan Assumptions & Excluded Costs</strong>
                    <ul className={styles.assumptionsList}>
                      {plan.assumptions.map((a, idx) => (
                        <li key={idx}>{a}</li>
                      ))}
                      <li>Excluded: {plan.excludedCosts.join(", ")}</li>
                    </ul>
                  </div>
                )}

                <div className={styles.milestoneList}>
                  {plan.milestones.map((ms) => {
                    const isOpen = expandedMilestones[ms.id] ?? true;
                    return (
                      <div key={ms.id} className={styles.milestoneCard}>
                        <div
                          className={styles.milestoneHead}
                          onClick={() =>
                            setExpandedMilestones((prev) => ({ ...prev, [ms.id]: !isOpen }))
                          }
                        >
                          <div>
                            <div className={styles.milestoneTitle}>
                              {ms.order}. {ms.title}
                            </div>
                            <div className={styles.taskDesc}>{ms.purpose}</div>
                          </div>
                          <div className={styles.milestoneMeta}>
                            <span>{ms.effort.minHours}–{ms.effort.maxHours}h</span>
                            <span>•</span>
                            <span>{ms.duration.minDays}–{ms.duration.maxDays}d</span>
                            <span>•</span>
                            <span>{formatCost(ms.cost)}</span>
                            {isOpen ? <ChevronUp size={18} /> : <ChevronDown size={18} />}
                          </div>
                        </div>

                        {isOpen && (
                          <div className={styles.taskList}>
                            {ms.tasks.map((t) => (
                              <div key={t.id} className={styles.taskRow}>
                                <div className={styles.taskTop}>
                                  <input
                                    type="text"
                                    className={styles.taskTitleInput}
                                    value={t.title}
                                    readOnly={plan.status === "approved"}
                                    onChange={(e) =>
                                      handleUpdateTaskTitle(ms.id, t.id, e.target.value)
                                    }
                                    aria-label={`Task title: ${t.title}`}
                                  />
                                  {plan.status === "draft" && (
                                    <button
                                      type="button"
                                      className={styles.smallBtn}
                                      onClick={() => handleRemoveTask(ms.id, t.id)}
                                      aria-label={`Remove ${t.title}`}
                                    >
                                      <Trash2 size={14} />
                                    </button>
                                  )}
                                </div>
                                <p className={styles.taskDesc}>{t.description}</p>
                                <div className={styles.taskMeta}>
                                  <span className={styles.tag}>
                                    Effort: {t.effort.minHours}–{t.effort.maxHours}h
                                  </span>
                                  <span className={styles.tag}>
                                    Duration: {t.duration.minDays}–{t.duration.maxDays}d
                                  </span>
                                  <span className={styles.tag}>Cost: {formatCost(t.cost)}</span>
                                  <span className={styles.tag}>Confidence: {t.confidence}</span>
                                  {t.linkedRequirements.length > 0 && (
                                    <span className={styles.tag}>
                                      Req: {t.linkedRequirements.join(", ")}
                                    </span>
                                  )}
                                </div>
                              </div>
                            ))}
                            {plan.status === "draft" && (
                              <div>
                                <button
                                  type="button"
                                  className={styles.smallBtn}
                                  onClick={() => handleAddTask(ms.id)}
                                >
                                  <Plus size={14} /> Add Task
                                </button>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </>
            )}
          </>
        )}
      </div>

      {baseline && (
        <div className={styles.card}>
          <div className={styles.header}>
            <div className={styles.titleGroup}>
              <h3 className={styles.title}>Scope Change Detection</h3>
              <p className={styles.subtitle}>
                Compare a new client request against your approved baseline without mutating it.
              </p>
            </div>
          </div>

          <textarea
            className={styles.textarea}
            placeholder="Paste a later client message or feature request to check against the approved scope..."
            value={newClientRequest}
            onChange={(e) => setNewClientRequest(e.target.value)}
          />
          <div>
            <Button
              variant="primary"
              isLoading={isCheckingScope}
              disabled={newClientRequest.trim().length < 10}
              onClick={handleScopeCheck}
            >
              Check Against Approved Baseline
            </Button>
          </div>
          {scopeError && <div className={styles.errorBox}>{scopeError}</div>}

          {scopeItems.map((item) => (
            <div key={item.id} className={styles.scopeItem}>
              <div className={styles.actionsRow}>
                <span className={styles.statusPill}>
                  {item.classification.replace(/_/g, " ")}
                </span>
                <span className={styles.tag}>Decision: {item.decision}</span>
              </div>
              <p className={styles.gateText}>
                <strong>Request:</strong> {item.requestSnippet}
              </p>
              <p className={styles.taskDesc}>
                <strong>Reason:</strong> {item.reason}
              </p>
              <p className={styles.taskDesc}>
                <strong>Likely impact:</strong> {item.likelyImpact}
              </p>
              <div className={styles.btnGroup}>
                {(["accepted", "rejected", "clarify", "deferred"] as ScopeDecision[]).map((dec) => (
                  <button
                    key={dec}
                    type="button"
                    className={styles.smallBtn}
                    onClick={() => handleScopeDecision(item.id, dec)}
                  >
                    {dec.charAt(0).toUpperCase() + dec.slice(1)}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      {baseline && (
        <div className={styles.card}>
          <div className={styles.header}>
            <div className={styles.titleGroup}>
              <h3 className={styles.title}>Completed Project Actuals</h3>
              <p className={styles.subtitle}>
                Optionally record actual hours, days, and cost to compare against your estimates.
              </p>
            </div>
          </div>

          <div className={styles.controlsRow}>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="actual-hours">
                Actual Hours
              </label>
              <input
                id="actual-hours"
                type="number"
                min={0.5}
                step={0.5}
                className={styles.input}
                value={actualHours}
                onChange={(e) => setActualHours(e.target.value)}
              />
            </div>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="actual-days">
                Actual Days
              </label>
              <input
                id="actual-days"
                type="number"
                min={0.5}
                step={0.5}
                className={styles.input}
                value={actualDays}
                onChange={(e) => setActualDays(e.target.value)}
              />
            </div>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="actual-cost">
                Actual Cost ({baseline.rateConfig.currency})
              </label>
              <input
                id="actual-cost"
                type="number"
                min={0}
                className={styles.input}
                value={actualCost}
                onChange={(e) => setActualCost(e.target.value)}
              />
            </div>
            <div className={styles.field} style={{ flex: 1, minWidth: 200 }}>
              <label className={styles.fieldLabel} htmlFor="variance-reason">
                Variance Reason (optional)
              </label>
              <input
                id="variance-reason"
                type="text"
                className={styles.input}
                placeholder="e.g. Client added extra revisions"
                value={varianceReason}
                onChange={(e) => setVarianceReason(e.target.value)}
              />
            </div>
            <label className={styles.fieldLabel} style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <input
                type="checkbox"
                checked={scopeChanged}
                onChange={(e) => setScopeChanged(e.target.checked)}
              />
              Scope changed
            </label>
            <Button variant="primary" onClick={handleSaveActuals}>
              Save Actuals
            </Button>
          </div>

          {savedActuals.length > 0 && (
            <div className={styles.milestoneList}>
              {savedActuals.map((rec) => (
                <div key={rec.id} className={styles.taskRow}>
                  <div className={styles.taskTop}>
                    <strong className={styles.fieldLabel}>
                      {rec.projectDomain} — {rec.projectTitle}
                    </strong>
                    <span className={styles.tag}>
                      {rec.scopeChanged ? "Scope Changed" : "On Scope"}
                    </span>
                  </div>
                  <div className={styles.taskMeta}>
                    <span>
                      Hours: Est {rec.estimatedMinHours}–{rec.estimatedMaxHours}h vs Actual{" "}
                      {rec.actualHours}h
                    </span>
                    <span>•</span>
                    <span>
                      Days: Est {rec.estimatedMinDays}–{rec.estimatedMaxDays}d vs Actual{" "}
                      {rec.actualDays}d
                    </span>
                    {rec.actualCost !== null && (
                      <>
                        <span>•</span>
                        <span>
                          Actual Cost: {rec.currency} {rec.actualCost.toLocaleString()}
                        </span>
                      </>
                    )}
                  </div>
                  {rec.varianceReason && (
                    <p className={styles.taskDesc}>Note: {rec.varianceReason}</p>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
