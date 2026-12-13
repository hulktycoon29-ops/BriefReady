import type {
  PlanGeneratePayload,
  ProjectPlan,
  ScopeCheckPayload,
  ScopeCheckResponse,
} from "@/types/planning";

async function parseErrorDetail(res: Response, fallback: string): Promise<string> {
  try {
    const data = (await res.json()) as { detail?: string };
    if (data?.detail) return data.detail;
  } catch {
    // ignore JSON parse errors
  }
  return fallback;
}

export async function generateProjectPlan(
  payload: PlanGeneratePayload
): Promise<ProjectPlan> {
  const res = await fetch("/api/plan/generate", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Requested-With": "BriefReady",
    },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, "Could not generate project plan."));
  }
  return (await res.json()) as ProjectPlan;
}

export async function checkScopeChange(
  payload: ScopeCheckPayload
): Promise<ScopeCheckResponse> {
  const res = await fetch("/api/plan/scope-check", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Requested-With": "BriefReady",
    },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    throw new Error(await parseErrorDetail(res, "Could not compare scope."));
  }
  return (await res.json()) as ScopeCheckResponse;
}
