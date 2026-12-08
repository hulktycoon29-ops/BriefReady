"use client";

import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Copy,
  Loader2,
  MessageSquare,
  Pencil,
  Send,
} from "lucide-react";
import { Button } from "@/components/ui/Button";
import { copyToClipboard } from "@/lib/clipboard";
import type { ClarificationQuestion, ConversationEntry } from "@/types/results";
import styles from "./ClarificationSystem.module.css";

interface ClarificationSystemProps {
  questions: ClarificationQuestion[];
  history: ConversationEntry[];
  currentRound: number;
  isUpdating: boolean;
  apiError?: string | null;
  onSubmitAnswers: (answers: Record<string, string>) => Promise<boolean> | boolean | void;
  onEditHistoryAnswer: (entryId: string, updatedAnswer: string) => Promise<boolean> | boolean | void;
}

export function ClarificationSystem({
  questions,
  history,
  currentRound,
  isUpdating,
  apiError = null,
  onSubmitAnswers,
  onEditHistoryAnswer,
}: ClarificationSystemProps) {
  const [draftAnswers, setDraftAnswers] = useState<Record<string, string>>({});
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [copiedAll, setCopiedAll] = useState(false);
  const [copiedQuestionId, setCopiedQuestionId] = useState<string | null>(null);

  const [editingEntryId, setEditingEntryId] = useState<string | null>(null);
  const [editingDraft, setEditingDraft] = useState("");
  const [editError, setEditError] = useState<string | null>(null);

  const copyTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) {
        clearTimeout(copyTimerRef.current);
      }
    };
  }, []);

  function scheduleCopyReset(callback: () => void) {
    if (copyTimerRef.current) {
      clearTimeout(copyTimerRef.current);
    }
    copyTimerRef.current = setTimeout(callback, 2000);
  }

  async function handleCopyQuestion(question: ClarificationQuestion) {
    const ok = await copyToClipboard(question.question);
    if (ok) {
      setCopiedQuestionId(question.id);
      setCopiedAll(false);
      scheduleCopyReset(() => setCopiedQuestionId(null));
    }
  }

  async function handleCopyAllQuestions() {
    if (questions.length === 0) {
      return;
    }
    const text = questions
      .map((item, index) => `${index + 1}. ${item.question}`)
      .join("\n");
    const ok = await copyToClipboard(text);
    if (ok) {
      setCopiedAll(true);
      setCopiedQuestionId(null);
      scheduleCopyReset(() => setCopiedAll(false));
    }
  }

  function handleDraftChange(questionId: string, value: string) {
    setDraftAnswers((prev) => ({ ...prev, [questionId]: value }));
    if (submitError) {
      setSubmitError(null);
    }
  }

  async function handleSubmit() {
    const nonEmpty: Record<string, string> = {};
    for (const question of questions) {
      const value = (draftAnswers[question.id] ?? "").trim();
      if (value.length > 0) {
        nonEmpty[question.id] = value;
      }
    }

    if (Object.keys(nonEmpty).length === 0) {
      setSubmitError("Please answer at least one question before submitting.");
      return;
    }

    setSubmitError(null);
    const ok = await onSubmitAnswers(nonEmpty);
    if (ok !== false) {
      setDraftAnswers((prev) => {
        const next = { ...prev };
        for (const id of Object.keys(nonEmpty)) {
          delete next[id];
        }
        return next;
      });
    }
  }

  function startEditing(entry: ConversationEntry) {
    setEditingEntryId(entry.id);
    setEditingDraft(entry.answer);
    setEditError(null);
  }

  function cancelEditing() {
    setEditingEntryId(null);
    setEditingDraft("");
    setEditError(null);
  }

  function saveEditing(entryId: string) {
    const trimmed = editingDraft.trim();
    if (!trimmed) {
      setEditError("Answer cannot be empty.");
      return;
    }
    setEditError(null);
    setEditingEntryId(null);
    setEditingDraft("");
    onEditHistoryAnswer(entryId, trimmed);
  }

  return (
    <section id="clarify" className={styles.section} aria-labelledby="clarify-heading">
      <div className={styles.card}>
        <div className={styles.header}>
          <div className={styles.titleGroup}>
            <h2 id="clarify-heading" className={styles.title}>
              Clarify Your Requirements
            </h2>
            <p className={styles.subtitle}>
              Answer any or all prioritized questions below. Submitting updates the analysis, project brief, and deliverables automatically.
            </p>
          </div>

          <div className={styles.headerActions}>
            <span className={styles.roundPill}>Round {currentRound}</span>
            {questions.length > 0 && (
              <Button
                variant="secondary"
                size="sm"
                onClick={handleCopyAllQuestions}
              >
                {copiedAll ? (
                  <>
                    <Check size={14} aria-hidden="true" />
                    <span>Copied All</span>
                  </>
                ) : (
                  <>
                    <Copy size={14} aria-hidden="true" />
                    <span>Copy All Questions</span>
                  </>
                )}
              </Button>
            )}
          </div>
        </div>

        {questions.length === 0 ? (
          <div className={styles.allResolved} role="status">
            <CheckCircle2 size={20} aria-hidden="true" />
            <span>
              All prioritized questions have been resolved! You can still edit any previous answer in the conversation history below.
            </span>
          </div>
        ) : (
          <>
            <div className={styles.questionsList}>
              {questions.map((item, index) => {
                const inputId = `clarify-${item.id}`;
                const isCopied = copiedQuestionId === item.id;
                const displayNumber = item.priority ?? index + 1;

                return (
                  <div key={item.id} className={styles.questionCard}>
                    <div className={styles.questionTop}>
                      <div className={styles.questionMeta}>
                        <span className={styles.priorityBadge}>Q{displayNumber}</span>
                        {item.category && (
                          <span className={styles.resolvesTag}>{item.category}</span>
                        )}
                      </div>

                      <button
                        type="button"
                        onClick={() => handleCopyQuestion(item)}
                        className={styles.copyOneBtn}
                      >
                        {isCopied ? (
                          <>
                            <Check size={12} aria-hidden="true" />
                            <span>Copied</span>
                          </>
                        ) : (
                          <>
                            <Copy size={12} aria-hidden="true" />
                            <span>Copy question</span>
                          </>
                        )}
                      </button>
                    </div>

                    <label htmlFor={inputId} className={styles.questionLabel}>
                      {item.question}
                    </label>

                    <textarea
                      id={inputId}
                      value={draftAnswers[item.id] ?? ""}
                      onChange={(event) => handleDraftChange(item.id, event.target.value)}
                      placeholder={item.placeholder ?? "Type your answer here..."}
                      disabled={isUpdating}
                      className={styles.answerTextarea}
                    />
                  </div>
                );
              })}
            </div>

            {(submitError || apiError) && (
              <div className={styles.errorBox} role="alert">
                <AlertCircle size={16} aria-hidden="true" />
                <span>{submitError || apiError}</span>
              </div>
            )}

            <div className={styles.submitFooter}>
              <span className={styles.submitHint}>
                You can answer a few questions now and return for the rest in another round.
              </span>

              <Button
                variant="primary"
                isLoading={isUpdating}
                onClick={handleSubmit}
              >
                {isUpdating ? (
                  <>
                    <Loader2 size={16} className={styles.spinner} aria-hidden="true" />
                    <span>Updating Analysis...</span>
                  </>
                ) : (
                  <>
                    <Send size={15} aria-hidden="true" />
                    <span>Submit Answers</span>
                  </>
                )}
              </Button>
            </div>
          </>
        )}
      </div>

      <div className={styles.card}>
        <div className={styles.historyHeader}>
          <div className={styles.historyTitleGroup}>
            <MessageSquare size={18} aria-hidden="true" />
            <h3 className={styles.historyTitle}>Conversation History</h3>
          </div>
          <span className={styles.historyCount}>
            {history.length} {history.length === 1 ? "reply" : "replies"} recorded
          </span>
        </div>

        {history.length === 0 ? (
          <div className={styles.historyEmpty}>
            No client replies submitted yet. Answers submitted above will be preserved here by round so you can review or edit them anytime.
          </div>
        ) : (
          <div className={styles.historyList}>
            {history.map((entry) => {
              const isEditing = editingEntryId === entry.id;

              return (
                <article key={entry.id} className={styles.historyItem}>
                  <div className={styles.historyTop}>
                    <div className={styles.historyMeta}>
                      <span className={styles.historyRound}>Round {entry.round}</span>
                      <span className={styles.historyTime}>{entry.submittedAt}</span>
                    </div>

                    {!isEditing && (
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={isUpdating}
                        onClick={() => startEditing(entry)}
                      >
                        <Pencil size={13} aria-hidden="true" />
                        <span>Edit Answer</span>
                      </Button>
                    )}
                  </div>

                  <p className={styles.historyQuestion}>{entry.question}</p>

                  {isEditing ? (
                    <>
                      <textarea
                        value={editingDraft}
                        onChange={(event) => {
                          setEditingDraft(event.target.value);
                          if (editError) {
                            setEditError(null);
                          }
                        }}
                        aria-label={`Edit answer for ${entry.question}`}
                        disabled={isUpdating}
                        className={styles.answerTextarea}
                      />
                      {editError && (
                        <div className={styles.errorBox} role="alert">
                          <AlertCircle size={15} aria-hidden="true" />
                          <span>{editError}</span>
                        </div>
                      )}
                      <div className={styles.editActions}>
                        <Button
                          variant="primary"
                          size="sm"
                          isLoading={isUpdating}
                          onClick={() => saveEditing(entry.id)}
                        >
                          <span>Save &amp; Re-analyze</span>
                        </Button>
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={isUpdating}
                          onClick={cancelEditing}
                        >
                          <span>Cancel</span>
                        </Button>
                      </div>
                    </>
                  ) : (
                    <p className={styles.historyAnswer}>{entry.answer}</p>
                  )}
                </article>
              );
            })}
          </div>
        )}
      </div>
    </section>
  );
}
