"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  BookmarkCheck,
  CheckCircle2,
  Copy,
  FolderOpen,
  History,
  Layers,
  Quote,
  Share2,
  ShieldOff,
  X,
} from "lucide-react";
import {
  createProjectShareLink,
  getCurrentUser,
  listProjectVersions,
  revokeProjectShareLinks,
  saveNewProject,
} from "@/lib/workspaceApi";
import { Header, type HeaderNavItem } from "@/components/layout/Header";
import { ClarificationSystem } from "@/components/results/ClarificationSystem";
import { DeliverablesChecklist } from "@/components/results/DeliverablesChecklist";
import { EditableBriefCard } from "@/components/results/EditableBriefCard";
import { ProjectPlanningSection } from "@/components/results/ProjectPlanningSection";
import { RequirementAnalysisSection } from "@/components/results/RequirementAnalysisSection";
import { analyzeClientReplies } from "@/lib/briefApi";
import {
  createInitialDeliverables,
  mergeDeliverablesWithResponse,
} from "@/lib/briefFormatters";
import type {
  BriefFieldKey,
  ConversationEntry,
  DeliverableItem,
  EditableBrief,
  ProjectAnalysisResponse,
} from "@/types/results";
import styles from "./ResultsDashboard.module.css";

const ANALYSIS_STORAGE_KEY = "briefready_latest_analysis";

const EMPTY_BRIEF: EditableBrief = {
  projectOverview: "",
  projectDomain: "",
  pages: "",
  features: "",
  designPreferences: "",
  timeline: "",
  contentResponsibilities: "",
};

const EMPTY_ANALYSIS: ProjectAnalysisResponse = {
  projectDomain: "",
  confirmed: [],
  unclear: [],
  missing: [],
  questions: [],
  brief: EMPTY_BRIEF,
  deliverables: [],
};

const DASHBOARD_NAV_ITEMS: HeaderNavItem[] = [
  { label: "New Request", href: "/" },
  { label: "Analysis", href: "#analysis" },
  { label: "Project Brief", href: "#brief" },
  { label: "Checklist", href: "#checklist" },
  { label: "Clarify", href: "#clarify" },
];

interface ResultsDashboardProps {
  initialRequest?: string;
  initialAnalysis?: ProjectAnalysisResponse;
}

function loadStoredAnalysis(): {
  originalRequest: string;
  analysis: ProjectAnalysisResponse;
} | null {
  if (typeof window === "undefined") {
    return null;
  }
  try {
    const stored = sessionStorage.getItem(ANALYSIS_STORAGE_KEY);
    if (!stored) {
      return null;
    }
    const parsed = JSON.parse(stored) as {
      originalRequest?: string;
      analysis?: ProjectAnalysisResponse;
    };
    if (!parsed.originalRequest || !parsed.analysis) {
      return null;
    }
    return {
      originalRequest: parsed.originalRequest,
      analysis: parsed.analysis,
    };
  } catch {
    return null;
  }
}

export function ResultsDashboard({
  initialRequest,
  initialAnalysis,
}: ResultsDashboardProps) {
  const router = useRouter();
  const isMountedRef = useRef(true);
  const hasAutoSavedRef = useRef(false);

  const [initialData] = useState(() => {
    if (initialAnalysis) {
      return {
        loaded: true,
        originalRequest: initialRequest ?? "",
        analysis: initialAnalysis,
      };
    }
    const stored = loadStoredAnalysis() as (ReturnType<typeof loadStoredAnalysis> & {
      projectId?: string;
      plan?: unknown;
      baseline?: unknown;
    }) | null;
    if (stored) {
      return {
        loaded: true,
        projectId: stored.projectId ?? null,
        originalRequest: stored.originalRequest,
        analysis: stored.analysis,
        plan: stored.plan ?? null,
        baseline: stored.baseline ?? null,
      };
    }
    return {
      loaded: false,
      projectId: null as string | null,
      originalRequest: "",
      analysis: EMPTY_ANALYSIS,
      plan: null as unknown,
      baseline: null as unknown,
    };
  });

  const hasLoaded = initialData.loaded;
  const [originalRequest] = useState(initialData.originalRequest);
  const [analysis, setAnalysis] = useState<ProjectAnalysisResponse>(
    () => initialData.analysis
  );
  const [history, setHistory] = useState<ConversationEntry[]>([]);
  const [roundCounter, setRoundCounter] = useState(1);
  const [isUpdating, setIsUpdating] = useState(false);
  const [updateBannerText, setUpdateBannerText] = useState<string | null>(null);
  const [errorBannerText, setErrorBannerText] = useState<string | null>(null);

  const [brief, setBrief] = useState<EditableBrief>(
    () => initialData.analysis.brief
  );
  const [editedBriefKeys, setEditedBriefKeys] = useState<Set<BriefFieldKey>>(
    () => new Set()
  );
  const [deliverables, setDeliverables] = useState<DeliverableItem[]>(() =>
    createInitialDeliverables(initialData.analysis.deliverables)
  );
  const [savedProjectId, setSavedProjectId] = useState<string | null>(
    () => ("projectId" in initialData ? initialData.projectId ?? null : null)
  );
  const [shareUrl, setShareUrl] = useState<string | null>(null);
  const [copiedLink, setCopiedLink] = useState(false);
  const [workspaceMsg, setWorkspaceMsg] = useState<string | null>(null);

  const handleCopyShareLink = async () => {
    if (!shareUrl) return;
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopiedLink(true);
      setTimeout(() => setCopiedLink(false), 2000);
    } catch {
      // ignore clipboard errors
    }
  };
  const [showVersions, setShowVersions] = useState(false);
  const [versions, setVersions] = useState<
    Array<{ id: string; versionNumber: number; summary: string; createdAt: string }>
  >([]);

  const handleToggleVersions = async () => {
    if (!savedProjectId) return;
    if (showVersions) {
      setShowVersions(false);
      return;
    }
    try {
      const list = await listProjectVersions(savedProjectId);
      setVersions(list);
      setShowVersions(true);
    } catch (err) {
      setWorkspaceMsg(err instanceof Error ? err.message : "Could not load version history.");
    }
  };

  const handleRevokeShare = async () => {
    if (!savedProjectId) return;
    try {
      await revokeProjectShareLinks(savedProjectId);
      setShareUrl(null);
      setWorkspaceMsg("All client share links for this project have been revoked.");
    } catch (err) {
      setWorkspaceMsg(err instanceof Error ? err.message : "Could not revoke share links.");
    }
  };

  const handleSaveProject = async () => {
    setWorkspaceMsg(null);
    try {
      const saved = await saveNewProject({
        title: brief.projectOverview.slice(0, 120) || "Untitled Project",
        originalRequest,
        analysis,
        brief,
        deliverables,
      });
      setSavedProjectId(saved.id);
      setWorkspaceMsg("Project saved to your account.");
    } catch (err) {
      setWorkspaceMsg(
        err instanceof Error
          ? `${err.message} (Sign in at /projects first)`
          : "Sign in at /projects to save."
      );
    }
  };

  const handleShareProject = async () => {
    if (!savedProjectId) {
      setWorkspaceMsg("Save the project first to generate a client share link.");
      return;
    }
    try {
      const { token } = await createProjectShareLink(savedProjectId);
      const url = `${window.location.origin}/share/${token}`;
      setShareUrl(url);
      setWorkspaceMsg("Client share link generated.");
    } catch (err) {
      setWorkspaceMsg(err instanceof Error ? err.message : "Could not create share link.");
    }
  };

  useEffect(() => {
    isMountedRef.current = true;
    if (!hasLoaded) {
      router.replace("/");
      return;
    }
    if (!savedProjectId && !hasAutoSavedRef.current) {
      hasAutoSavedRef.current = true;
      void getCurrentUser()
        .then((u) => {
          if (!u) return;
          return saveNewProject({
            title: brief.projectOverview.slice(0, 120) || "Untitled Project",
            originalRequest,
            analysis,
            brief,
            deliverables,
          }).then((saved) => {
            setSavedProjectId(saved.id);
            setWorkspaceMsg("Project automatically saved to your account.");
          });
        })
        .catch(() => {});
    }
    return () => {
      isMountedRef.current = false;
    };
  }, [hasLoaded, router]);

  function applyApiResponse(
    nextAnalysis: ProjectAnalysisResponse,
    nextHistory: ConversationEntry[],
    bannerMessage: string
  ) {
    setAnalysis(nextAnalysis);
    setHistory(nextHistory);
    setBrief((prevBrief) => {
      const updated = { ...nextAnalysis.brief };
      for (const key of editedBriefKeys) {
        updated[key] = prevBrief[key];
      }
      return updated;
    });
    setDeliverables((prevItems) =>
      mergeDeliverablesWithResponse(prevItems, nextAnalysis.deliverables)
    );
    setUpdateBannerText(bannerMessage);
  }

  async function handleSubmitAnswers(
    answersByQuestionId: Record<string, string>
  ): Promise<boolean> {
    const currentRound = roundCounter;
    const timestamp = new Date().toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });

    const newEntries: ConversationEntry[] = [];
    for (const question of analysis.questions) {
      const answer = answersByQuestionId[question.id];
      if (!answer) {
        continue;
      }
      newEntries.push({
        id: `${question.id}-r${currentRound}-${Date.now()}`,
        questionId: question.id,
        question: question.question,
        answer,
        round: currentRound,
        submittedAt: `Round ${currentRound} • ${timestamp}`,
      });
    }

    if (newEntries.length === 0) {
      return false;
    }

    const nextHistory = [...history, ...newEntries];
    setIsUpdating(true);
    setUpdateBannerText(null);
    setErrorBannerText(null);

    try {
      const nextAnalysis = await analyzeClientReplies({
        originalRequest,
        history: nextHistory,
      });

      if (!isMountedRef.current) {
        return false;
      }

      sessionStorage.setItem(
        ANALYSIS_STORAGE_KEY,
        JSON.stringify({ originalRequest, analysis: nextAnalysis })
      );

      setRoundCounter((prev) => prev + 1);
      applyApiResponse(
        nextAnalysis,
        nextHistory,
        `Round ${currentRound} processed (${newEntries.length} ${
          newEntries.length === 1 ? "reply" : "replies"
        }). Requirement analysis, brief, and deliverables have been updated.`
      );
      return true;
    } catch (error) {
      if (isMountedRef.current) {
        setErrorBannerText(
          error instanceof Error
            ? error.message
            : "Failed to process clarification answers. Please try again."
        );
      }
      return false;
    } finally {
      if (isMountedRef.current) {
        setIsUpdating(false);
      }
    }
  }

  async function handleEditHistoryAnswer(
    entryId: string,
    updatedAnswer: string
  ): Promise<boolean> {
    const nextHistory = history.map((entry) =>
      entry.id === entryId ? { ...entry, answer: updatedAnswer } : entry
    );

    setIsUpdating(true);
    setUpdateBannerText(null);
    setErrorBannerText(null);

    try {
      const nextAnalysis = await analyzeClientReplies({
        originalRequest,
        history: nextHistory,
      });

      if (!isMountedRef.current) {
        return false;
      }

      sessionStorage.setItem(
        ANALYSIS_STORAGE_KEY,
        JSON.stringify({ originalRequest, analysis: nextAnalysis })
      );

      applyApiResponse(
        nextAnalysis,
        nextHistory,
        "Previous client reply updated and re-analyzed across your brief and deliverables."
      );
      return true;
    } catch (error) {
      if (isMountedRef.current) {
        setErrorBannerText(
          error instanceof Error
            ? error.message
            : "Failed to re-analyze updated answer. Please try again."
        );
      }
      return false;
    } finally {
      if (isMountedRef.current) {
        setIsUpdating(false);
      }
    }
  }

  function handleBriefFieldChange(key: BriefFieldKey, value: string) {
    setBrief((prev) => ({ ...prev, [key]: value }));
    setEditedBriefKeys((prev) => {
      const next = new Set(prev);
      next.add(key);
      return next;
    });
  }

  function handleResetBriefToAnalysis() {
    setBrief(analysis.brief);
    setEditedBriefKeys(new Set());
  }

  function handleToggleDeliverable(id: string) {
    setDeliverables((prev) =>
      prev.map((item) =>
        item.id === id ? { ...item, completed: !item.completed } : item
      )
    );
  }

  function handleAddDeliverable(label: string) {
    setDeliverables((prev) => [
      ...prev,
      {
        id: `custom-${Date.now()}`,
        label,
        completed: false,
        source: "custom",
      },
    ]);
  }

  function handleRemoveDeliverable(id: string) {
    setDeliverables((prev) => prev.filter((item) => item.id !== id));
  }

  if (!hasLoaded) {
    return null;
  }

  return (
    <div className={styles.page}>
      <Header navItems={DASHBOARD_NAV_ITEMS} badgeLabel="Results Dashboard" solid />

      <main className={styles.main}>
        <section className={styles.topHeader} aria-labelledby="dashboard-title">
          <div className={styles.titleRow}>
            <div className={styles.titleGroup}>
              <Link href="/" className={styles.backLink}>
                <ArrowLeft size={15} aria-hidden="true" />
                <span>Back to Request Input</span>
              </Link>
              <h1 id="dashboard-title" className={styles.pageTitle}>
                Your Project Breakdown
              </h1>
            </div>

            <div style={{ display: "flex", gap: "0.6rem", flexWrap: "wrap", alignItems: "center" }}>
              <div className={styles.domainBadge}>
                <Layers size={15} className={styles.domainIcon} aria-hidden="true" />
                <span>Domain: {analysis.projectDomain}</span>
              </div>
              <button type="button" className={styles.backLink} onClick={handleSaveProject}>
                <BookmarkCheck size={15} aria-hidden="true" />
                <span>{savedProjectId ? "Saved" : "Save Project"}</span>
              </button>
              <button type="button" className={styles.backLink} onClick={handleShareProject}>
                <Share2 size={15} aria-hidden="true" />
                <span>Share Client Link</span>
              </button>
              {savedProjectId && (
                <button type="button" className={styles.backLink} onClick={handleToggleVersions}>
                  <History size={15} aria-hidden="true" />
                  <span>{showVersions ? "Hide History" : "Version History"}</span>
                </button>
              )}
              {shareUrl && (
                <button type="button" className={styles.backLink} onClick={handleRevokeShare}>
                  <ShieldOff size={15} aria-hidden="true" />
                  <span>Revoke Link</span>
                </button>
              )}
              <Link href="/projects" className={styles.backLink}>
                <FolderOpen size={15} aria-hidden="true" />
                <span>My Projects</span>
              </Link>
            </div>
          </div>

          {(workspaceMsg || shareUrl) && (
            <div className={styles.updateBanner} role="status">
              <div className={styles.updateBannerContent}>
                <CheckCircle2 size={18} className={styles.updateBannerIcon} aria-hidden="true" />
                <div>
                  {workspaceMsg && <div className={styles.updateBannerTitle}>{workspaceMsg}</div>}
                  {shareUrl && (
                    <div
                      className={styles.updateBannerDetail}
                      style={{ display: "flex", alignItems: "center", gap: "0.75rem", flexWrap: "wrap" }}
                    >
                      <span>
                        Client Link: <a href={shareUrl} target="_blank" rel="noreferrer">{shareUrl}</a>
                      </span>
                      <button type="button" className={styles.backLink} onClick={handleCopyShareLink}>
                        <Copy size={15} aria-hidden="true" />
                        <span>{copiedLink ? "Copied!" : "Copy Link"}</span>
                      </button>
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}

          {showVersions && (
            <div className={styles.requestCard}>
              <div className={styles.requestHeader}>
                <span className={styles.requestLabel}>
                  <History size={14} aria-hidden="true" />
                  <span>Version History</span>
                </span>
              </div>
              {versions.length === 0 ? (
                <p className={styles.requestText}>No versions recorded yet.</p>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
                  {versions.map((v) => (
                    <div
                      key={v.id}
                      style={{
                        display: "flex",
                        justifyContent: "space-between",
                        gap: "1rem",
                        flexWrap: "wrap",
                        padding: "0.55rem 0.75rem",
                        borderRadius: 10,
                        background: "rgba(255,249,250,0.85)",
                      }}
                    >
                      <strong style={{ color: "#190b12" }}>
                        v{v.versionNumber} — {v.summary}
                      </strong>
                      <span style={{ color: "#3b1b28", fontSize: "0.9rem" }}>
                        {new Date(v.createdAt).toLocaleString()}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className={styles.requestCard}>
            <div className={styles.requestHeader}>
              <span className={styles.requestLabel}>
                <Quote size={14} aria-hidden="true" />
                <span>Original Client Request</span>
              </span>
              <span className={styles.requestBadge}>Preserved Reference</span>
            </div>
            <p className={styles.requestText}>&ldquo;{originalRequest}&rdquo;</p>
          </div>
        </section>

        {errorBannerText && (
          <div className={styles.updateBanner} role="alert">
            <div className={styles.updateBannerContent}>
              <AlertCircle
                size={20}
                className={styles.updateBannerIcon}
                aria-hidden="true"
              />
              <div>
                <p className={styles.updateBannerTitle}>Update Failed</p>
                <p className={styles.updateBannerDetail}>{errorBannerText}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setErrorBannerText(null)}
              className={styles.dismissBtn}
              aria-label="Dismiss error notice"
            >
              <X size={16} aria-hidden="true" />
            </button>
          </div>
        )}

        {updateBannerText && (
          <div className={styles.updateBanner} role="status">
            <div className={styles.updateBannerContent}>
              <CheckCircle2
                size={20}
                className={styles.updateBannerIcon}
                aria-hidden="true"
              />
              <div>
                <p className={styles.updateBannerTitle}>Analysis Updated</p>
                <p className={styles.updateBannerDetail}>{updateBannerText}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setUpdateBannerText(null)}
              className={styles.dismissBtn}
              aria-label="Dismiss status notice"
            >
              <X size={16} aria-hidden="true" />
            </button>
          </div>
        )}

        <RequirementAnalysisSection analysis={analysis} />

        <div className={styles.workspaceGrid}>
          <EditableBriefCard
            brief={brief}
            editedKeys={editedBriefKeys}
            onChangeField={handleBriefFieldChange}
            onResetToAnalysis={handleResetBriefToAnalysis}
          />
          <DeliverablesChecklist
            items={deliverables}
            onToggle={handleToggleDeliverable}
            onAdd={handleAddDeliverable}
            onRemove={handleRemoveDeliverable}
          />
        </div>

        <ClarificationSystem
          questions={analysis.questions}
          history={history}
          currentRound={roundCounter}
          isUpdating={isUpdating}
          apiError={errorBannerText}
          onSubmitAnswers={handleSubmitAnswers}
          onEditHistoryAnswer={handleEditHistoryAnswer}
        />

        <ProjectPlanningSection
          projectId={savedProjectId}
          initialPlan={"plan" in initialData ? (initialData.plan as never) : null}
          initialBaseline={"baseline" in initialData ? (initialData.baseline as never) : null}
          analysis={analysis}
          brief={brief}
          deliverables={deliverables}
        />
      </main>
    </div>
  );
}
