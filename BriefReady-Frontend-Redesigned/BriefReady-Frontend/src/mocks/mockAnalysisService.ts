import { MOCK_INITIAL_ANALYSIS } from "@/data/resultsSample";
import type {
  ClarificationQuestion,
  ConfirmedRequirement,
  ConversationEntry,
  EditableBrief,
  MissingRequirement,
  ProjectAnalysisResponse,
  UnclearRequirement,
} from "@/types/results";

/**
 * TEMPORARY MOCK SERVICE
 * Simulates backend AI responses for `analyzeRequest(text)` and
 * `analyzeReply(originalText, clientReply)` during frontend-only development.
 *
 * Replace calls in `src/lib/briefApi.ts` with real `fetch("/api/...")` requests
 * once the backend endpoints are wired.
 */

const SIMULATED_DELAY_MS = 950;

const VAGUE_REPLY_PATTERN =
  /\b(not sure|unsure|maybe|tbd|to be decided|don'?t know|unknown|later|depends)\b/i;

function delay(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function isVagueMockReply(answer: string): boolean {
  const trimmed = answer.trim();
  return trimmed.length < 2 || VAGUE_REPLY_PATTERN.test(trimmed);
}

export async function mockAnalyzeRequest(): Promise<ProjectAnalysisResponse> {
  await delay(SIMULATED_DELAY_MS);
  return structuredClone(MOCK_INITIAL_ANALYSIS);
}

export async function mockAnalyzeReply(params: {
  originalRequest: string;
  history: ConversationEntry[];
}): Promise<ProjectAnalysisResponse> {
  await delay(SIMULATED_DELAY_MS);

  const confirmed: ConfirmedRequirement[] = [...MOCK_INITIAL_ANALYSIS.confirmed];
  let unclear: UnclearRequirement[] = [...MOCK_INITIAL_ANALYSIS.unclear];
  let missing: MissingRequirement[] = [...MOCK_INITIAL_ANALYSIS.missing];
  const brief: EditableBrief = { ...MOCK_INITIAL_ANALYSIS.brief };
  const deliverables = [...MOCK_INITIAL_ANALYSIS.deliverables];

  // Keep latest answer per questionId while preserving multi-round order
  const latestByQuestionId = new Map<string, ConversationEntry>();
  for (const entry of params.history) {
    latestByQuestionId.set(entry.questionId, entry);
  }

  const remainingQuestions: ClarificationQuestion[] = [];

  for (const q of MOCK_INITIAL_ANALYSIS.questions) {
    const reply = latestByQuestionId.get(q.id);
    if (!reply) {
      remainingQuestions.push(q);
      continue;
    }

    const answer = reply.answer.trim();
    const ambiguous = isVagueMockReply(answer);

    if (q.id === "sample-q-1") {
      missing = missing.filter((item) => item.id !== "miss-pages");
      if (ambiguous) {
        unclear.push({
          id: "unc-pages-mock",
          title: "Number of pages – needs exact count",
          supportingPhrase: answer,
          reason:
            "Your reply leaves the exact page list open. Confirming specific pages helps finalize navigation.",
        });
        remainingQuestions.push(q);
      } else {
        confirmed.push({
          id: `conf-${q.id}`,
          title: `Page scope: ${answer}`,
          supportingPhrase: answer,
          sourceLabel: `Client reply (Round ${reply.round})`,
        });
        brief.pages = answer;
        deliverables.push(`Defined page build (${answer})`);
      }
      continue;
    }

    if (q.id === "sample-q-2") {
      missing = missing.filter((item) => item.id !== "miss-payments");
      if (ambiguous) {
        unclear.push({
          id: "unc-payments-mock",
          title: "Online payment functionality – undecided",
          supportingPhrase: answer,
          reason:
            "Payment integration affects checkout scope and testing. Confirm whether online payments are needed.",
        });
        remainingQuestions.push(q);
      } else {
        const noPayments =
          /^(no|nope|none|catalog only|without)\b/i.test(answer) ||
          /\b(no payment|no checkout|catalog only|browse only)\b/i.test(answer);

        confirmed.push({
          id: `conf-${q.id}`,
          title: noPayments
            ? "Catalog-only browsing (no online payments)"
            : "Online payment & checkout functionality",
          supportingPhrase: answer,
          sourceLabel: `Client reply (Round ${reply.round})`,
        });
        brief.features = noPayments
          ? "Product pages, Contact section, Catalog-only browsing (no online payments)"
          : `Product pages, Contact section, Online payments (${answer})`;

        if (!noPayments) {
          deliverables.push("Online payment & checkout integration");
        }
      }
      continue;
    }

    if (q.id === "sample-q-3") {
      missing = missing.filter((item) => item.id !== "miss-content");
      if (ambiguous) {
        unclear.push({
          id: "unc-content-mock",
          title: "Content and image responsibilities – undecided",
          supportingPhrase: answer,
          reason:
            "Clarifying who supplies photography and copy prevents production delays.",
        });
        remainingQuestions.push(q);
      } else {
        const needsCreation =
          /^(no|nope)\b/i.test(answer) ||
          /\b(need you|you provide|agency|copywriter|write for us)\b/i.test(answer);

        confirmed.push({
          id: `conf-${q.id}`,
          title: needsCreation
            ? "Content & image production needed from project team"
            : "Client-supplied product images and descriptions",
          supportingPhrase: answer,
          sourceLabel: `Client reply (Round ${reply.round})`,
        });
        brief.contentResponsibilities = answer;
        deliverables.push(
          needsCreation
            ? "Product copywriting and image sourcing/formatting"
            : "Content integration using client-supplied images & copy"
        );
      }
      continue;
    }

    if (q.id === "sample-q-4") {
      unclear = unclear.filter((item) => item.id !== "unc-design-style");
      if (ambiguous) {
        unclear.push({
          id: "unc-design-style",
          title: "Design style – still open",
          supportingPhrase: answer,
          reason:
            "Sharing 1–2 concrete style references or layout preferences will lock in the visual direction.",
        });
        remainingQuestions.push(q);
      } else {
        confirmed.push({
          id: `conf-${q.id}`,
          title: `Design direction: ${answer}`,
          supportingPhrase: answer,
          sourceLabel: `Client reply (Round ${reply.round})`,
        });
        brief.designPreferences = answer;
        deliverables.push(`Custom UI styling (${answer})`);
      }
      continue;
    }

    if (q.id === "sample-q-5") {
      unclear = unclear.filter((item) => item.id !== "unc-deadline");
      if (ambiguous) {
        unclear.push({
          id: "unc-deadline",
          title: "Deadline – still open",
          supportingPhrase: answer,
          reason:
            "A concrete week count or target launch date is needed to plan milestones.",
        });
        remainingQuestions.push(q);
      } else {
        confirmed.push({
          id: `conf-${q.id}`,
          title: `Target timeline: ${answer}`,
          supportingPhrase: answer,
          sourceLabel: `Client reply (Round ${reply.round})`,
        });
        brief.timeline = answer;
      }
      continue;
    }
  }

  return {
    projectDomain: MOCK_INITIAL_ANALYSIS.projectDomain,
    confirmed,
    unclear,
    missing,
    questions: remainingQuestions,
    brief,
    deliverables,
  };
}
