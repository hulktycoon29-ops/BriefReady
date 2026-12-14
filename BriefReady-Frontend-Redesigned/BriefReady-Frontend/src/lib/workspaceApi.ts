export interface AuthUser {
  id: string;
  name: string;
  email: string;
}

export interface SavedProjectSummary {
  id: string;
  title: string;
  status: string;
  currentVersion: number;
  sourceLanguage: string;
  createdAt: string;
  updatedAt: string;
}

export interface SavedProjectDetail extends SavedProjectSummary {
  originalRequest: string;
  normalizedRequest: string;
  analysis: Record<string, unknown>;
  brief: Record<string, unknown>;
  deliverables: unknown[];
  plan: Record<string, unknown> | null;
  baseline: Record<string, unknown> | null;
}

export interface ProcessedInputResult {
  inputType: string;
  originalText: string;
  normalizedText: string;
  detectedLanguage: string;
  wasTranslated: boolean;
}

export interface HistoricalCalibration {
  available: boolean;
  sampleCount: number;
  multiplier: number;
  message: string;
}

async function parseErr(res: Response, fallback: string): Promise<string> {
  try {
    const data = (await res.json()) as { detail?: string };
    if (data?.detail) return data.detail;
  } catch {
    // ignore
  }
  return fallback;
}

export async function getCurrentUser(): Promise<AuthUser | null> {
  const res = await fetch("/api/auth/me", { credentials: "include" });
  if (!res.ok) return null;
  return (await res.json()) as AuthUser;
}

export async function loginUser(email: string, password: string): Promise<AuthUser> {
  const res = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Requested-With": "BriefReady" },
    credentials: "include",
    body: JSON.stringify({ email, password }),
  });
  if (!res.ok) throw new Error(await parseErr(res, "Login failed."));
  return (await res.json()) as AuthUser;
}

export async function registerUser(
  name: string,
  email: string,
  password: string
): Promise<AuthUser> {
  const res = await fetch("/api/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Requested-With": "BriefReady" },
    credentials: "include",
    body: JSON.stringify({ name, email, password }),
  });
  if (!res.ok) throw new Error(await parseErr(res, "Registration failed."));
  return (await res.json()) as AuthUser;
}

export async function logoutUser(): Promise<void> {
  await fetch("/api/auth/logout", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Requested-With": "BriefReady" },
    credentials: "include",
    body: "{}",
  });
}

export async function listSavedProjects(): Promise<SavedProjectSummary[]> {
  const res = await fetch("/api/projects", { credentials: "include" });
  if (!res.ok) throw new Error(await parseErr(res, "Could not load saved projects."));
  const data = (await res.json()) as { projects: SavedProjectSummary[] };
  return data.projects;
}

export async function saveNewProject(payload: {
  title: string;
  originalRequest: string;
  analysis: unknown;
  brief: unknown;
  deliverables: unknown[];
}): Promise<SavedProjectDetail> {
  const res = await fetch("/api/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Requested-With": "BriefReady" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseErr(res, "Could not save project."));
  return (await res.json()) as SavedProjectDetail;
}

export async function getSavedProject(id: string): Promise<SavedProjectDetail> {
  const res = await fetch(`/api/projects/${id}`, { credentials: "include" });
  if (!res.ok) throw new Error(await parseErr(res, "Could not load project."));
  return (await res.json()) as SavedProjectDetail;
}

export async function deleteSavedProject(id: string): Promise<void> {
  const res = await fetch(`/api/projects/${id}`, {
    method: "DELETE",
    headers: { "X-Requested-With": "BriefReady" },
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseErr(res, "Could not delete project."));
}

export async function createProjectShareLink(
  projectId: string
): Promise<{ token: string; expiresAt: string }> {
  const res = await fetch(`/api/projects/${projectId}/share`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Requested-With": "BriefReady" },
    credentials: "include",
    body: JSON.stringify({ expiresInDays: 14 }),
  });
  if (!res.ok) throw new Error(await parseErr(res, "Could not create share link."));
  return (await res.json()) as { token: string; expiresAt: string };
}

export async function revokeProjectShareLinks(projectId: string): Promise<void> {
  const res = await fetch(`/api/projects/${projectId}/share`, {
    method: "DELETE",
    headers: { "X-Requested-With": "BriefReady" },
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseErr(res, "Could not revoke share links."));
}

export async function listProjectVersions(projectId: string): Promise<
  Array<{
    id: string;
    versionNumber: number;
    summary: string;
    createdAt: string;
  }>
> {
  const res = await fetch(`/api/projects/${projectId}/versions`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseErr(res, "Could not load version history."));
  const data = (await res.json()) as {
    versions: Array<{
      id: string;
      versionNumber: number;
      summary: string;
      createdAt: string;
    }>;
  };
  return data.versions;
}

export async function processUploadedInput(file: File): Promise<ProcessedInputResult> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch("/api/inputs/process", {
    method: "POST",
    headers: { "X-Requested-With": "BriefReady" },
    body: form,
  });
  if (!res.ok) throw new Error(await parseErr(res, "Could not process uploaded file."));
  return (await res.json()) as ProcessedInputResult;
}

export async function getHistoricalCalibration(
  domain: string
): Promise<HistoricalCalibration | null> {
  const res = await fetch(
    `/api/projects/historical-calibration?domain=${encodeURIComponent(domain)}`,
    { credentials: "include" }
  );
  if (!res.ok) return null;
  return (await res.json()) as HistoricalCalibration;
}

export async function updateSavedProject(
  projectId: string,
  payload: {
    title?: string;
    analysis?: unknown;
    brief?: unknown;
    deliverables?: unknown[];
    plan?: unknown;
    baseline?: unknown;
    status?: string;
    versionSummary?: string;
  }
): Promise<SavedProjectDetail> {
  const res = await fetch(`/api/projects/${projectId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json", "X-Requested-With": "BriefReady" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseErr(res, "Could not update project."));
  return (await res.json()) as SavedProjectDetail;
}

export async function saveProjectActuals(
  projectId: string,
  payload: {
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
  }
): Promise<void> {
  const res = await fetch(`/api/projects/${projectId}/actuals`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Requested-With": "BriefReady" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseErr(res, "Could not save actuals."));
}

export async function listProjectActuals(projectId: string) {
  const res = await fetch(`/api/projects/${projectId}/actuals`, { credentials: "include" });
  if (!res.ok) throw new Error(await parseErr(res, "Could not load project actuals."));
  const data = (await res.json()) as {
    actuals: Array<{
      id: string;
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
    }>;
  };
  return data.actuals;
}

export async function listScopeDecisions(projectId: string) {
  const res = await fetch(`/api/projects/${projectId}/scope-decisions`, {
    credentials: "include",
  });
  if (!res.ok) throw new Error(await parseErr(res, "Could not load scope decisions."));
  const data = (await res.json()) as {
    decisions: Array<{
      id: string;
      requestSnippet: string;
      classification: string;
      reason: string;
      likelyImpact: string;
      decision: string;
      decidedAt: string | null;
    }>;
  };
  return data.decisions;
}

export async function recordScopeDecision(
  projectId: string,
  payload: {
    requestSnippet: string;
    classification: string;
    reason: string;
    likelyImpact: string;
    decision: "accepted" | "rejected" | "clarify" | "deferred";
  }
): Promise<void> {
  const res = await fetch(`/api/projects/${projectId}/scope-decisions`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Requested-With": "BriefReady" },
    credentials: "include",
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseErr(res, "Could not record scope decision."));
}
