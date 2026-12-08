import type {
  ConversationEntry,
  ProjectAnalysisResponse,
} from "@/types/results";

/**
 * Frontend API Boundary
 *
 * Connects to the BriefReady FastAPI backend endpoints:
 * - POST /api/analyze
 * - POST /api/analyze-reply
 * - GET /api/health
 */

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? ""
).replace(/\/+$/, "");

interface ApiErrorPayload {
  error?: string;
  code?: string;
}

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as ApiErrorPayload;
    if (data && typeof data.error === "string" && data.error.trim()) {
      return data.error;
    }
  } catch {
    // Ignore JSON parse errors on non-JSON error bodies
  }
  return `Request failed with status ${response.status}.`;
}

export async function analyzeProjectRequest(
  originalRequest: string
): Promise<ProjectAnalysisResponse> {
  const response = await fetch(`${API_BASE_URL}/api/analyze`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-Requested-With": "BriefReady",
    },
    body: JSON.stringify({ originalRequest }),
  });

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }

  return (await response.json()) as ProjectAnalysisResponse;
}

export async function analyzeClientReplies(params: {
  originalRequest: string;
  history: ConversationEntry[];
}): Promise<ProjectAnalysisResponse> {
  const response = await fetch(`${API_BASE_URL}/api/analyze-reply`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-Requested-With": "BriefReady",
    },
    body: JSON.stringify({
      originalRequest: params.originalRequest,
      history: params.history,
    }),
  });

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }

  return (await response.json()) as ProjectAnalysisResponse;
}

export async function checkBackendHealth(): Promise<{
  status: string;
  aiReady: boolean;
  modelLoaded: boolean;
}> {
  const response = await fetch(`${API_BASE_URL}/api/health`, {
    method: "GET",
    credentials: "include",
  });

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }

  return (await response.json()) as {
    status: string;
    aiReady: boolean;
    modelLoaded: boolean;
  };
}
