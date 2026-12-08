export interface ConfirmedRequirement {
  id: string;
  title: string;
  supportingPhrase: string;
  sourceLabel?: string;
}

export interface UnclearRequirement {
  id: string;
  title: string;
  supportingPhrase: string;
  reason: string;
}

export interface MissingRequirement {
  id: string;
  title: string;
  explanation: string;
}

/**
 * Represents a dynamic question returned by the AI backend.
 * The frontend makes no assumptions about wording, count, or category.
 */
export interface ClarificationQuestion {
  id: string;
  question: string;
  priority?: number;
  category?: string;
  placeholder?: string;
}

export interface ConversationEntry {
  id: string;
  questionId: string;
  question: string;
  answer: string;
  round: number;
  submittedAt: string;
}

export interface ClientReplyInput {
  questionId: string;
  question: string;
  answer: string;
}

export interface EditableBrief {
  projectOverview: string;
  projectDomain: string;
  pages: string;
  features: string;
  designPreferences: string;
  timeline: string;
  contentResponsibilities: string;
}

export type BriefFieldKey = keyof EditableBrief;

export interface DeliverableItem {
  id: string;
  label: string;
  completed: boolean;
  source: "confirmed" | "custom";
}

/**
 * Expected response shape from backend endpoints wrapping
 * `analyzeRequest(text)` and `analyzeReply(originalText, clientReply)`.
 */
export interface ProjectAnalysisResponse {
  projectDomain: string;
  confirmed: ConfirmedRequirement[];
  unclear: UnclearRequirement[];
  missing: MissingRequirement[];
  questions: ClarificationQuestion[];
  brief: EditableBrief;
  deliverables: string[];
}
