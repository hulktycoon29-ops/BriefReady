"use client";

import { Suspense, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { CheckCircle2 } from "lucide-react";
import { Header } from "@/components/layout/Header";
import { Button } from "@/components/ui/Button";

interface SharedQuestion {
  id: string;
  question: string;
  placeholder?: string;
}

interface SharedProjectView {
  projectTitle: string;
  projectDomain: string;
  questions: SharedQuestion[];
  confirmedCount: number;
  unclearCount: number;
  missingCount: number;
  currentVersion: number;
}

function SharedProjectContent() {
  const params = useParams<{ token: string }>();
  const token = params?.token ?? "";
  const [data, setData] = useState<SharedProjectView | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submittedNotice, setSubmittedNotice] = useState<string | null>(null);

  useEffect(() => {
    if (!token) return;
    fetch(`/api/share/${token}`)
      .then(async (res) => {
        if (!res.ok) {
          const err = (await res.json().catch(() => ({}))) as { detail?: string };
          throw new Error(err.detail || "Share link is invalid or expired.");
        }
        return (await res.json()) as SharedProjectView;
      })
      .then(setData)
      .catch((e) => setError(e instanceof Error ? e.message : "Could not load shared project."));
  }, [token]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!data) return;
    const replies = data.questions
      .filter((q) => (answers[q.id] || "").trim().length > 0)
      .map((q) => ({
        questionId: q.id,
        question: q.question,
        answer: answers[q.id].trim(),
      }));

    if (replies.length === 0) return;
    setSubmitting(true);
    setError(null);
    try {
      const res = await fetch(`/api/share/${token}/reply`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Requested-With": "BriefReady" },
        body: JSON.stringify({ replies }),
      });
      if (!res.ok) {
        const err = (await res.json().catch(() => ({}))) as { detail?: string };
        throw new Error(err.detail || "Could not submit replies.");
      }
      const updated = (await res.json()) as {
        currentVersion: number;
        remainingQuestions: SharedQuestion[];
        confirmedCount: number;
      };
      setData({
        ...data,
        questions: updated.remainingQuestions,
        confirmedCount: updated.confirmedCount,
        currentVersion: updated.currentVersion,
      });
      setAnswers({});
      setSubmittedNotice(
        `Thank you! Your answers were saved (Version ${updated.currentVersion}).`
      );
      setTimeout(() => setSubmittedNotice(null), 5000);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not submit replies.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        background: "linear-gradient(180deg, #fceef2, #f5d8e2 45%, #fceef2)",
      }}
    >
      <Header solid badgeLabel="Client Clarification" />
      <main style={{ maxWidth: 820, margin: "0 auto", padding: "7rem 1.5rem 4rem" }}>
        <div
          style={{
            background: "linear-gradient(145deg, rgba(246,214,224,.94), rgba(235,188,204,.9))",
            border: "3px solid rgba(127,29,63,.38)",
            borderRadius: 20,
            padding: "1.8rem",
            display: "flex",
            flexDirection: "column",
            gap: "1.25rem",
          }}
        >
          {error && <p style={{ color: "#7f1d3f", fontWeight: 700 }}>{error}</p>}
          {!data && !error && <p style={{ color: "#190b12" }}>Loading clarification questions...</p>}
          {data && (
            <>
              <div>
                <h1 style={{ fontSize: "1.9rem", fontWeight: 800, color: "#190b12" }}>
                  {data.projectTitle}
                </h1>
                <p style={{ color: "#3b1b28", fontWeight: 600 }}>
                  {data.projectDomain} • Version {data.currentVersion} • {data.confirmedCount} Confirmed
                </p>
              </div>

              {submittedNotice && (
                <div
                  role="status"
                  aria-live="polite"
                  style={{
                    position: "fixed",
                    top: "5.25rem",
                    right: "1.5rem",
                    zIndex: 120,
                    padding: "1rem 1.25rem",
                    borderRadius: 14,
                    background: "#5c1330",
                    border: "2px solid #f6dce4",
                    color: "#fff9fa",
                    fontWeight: 700,
                    fontSize: "1.02rem",
                    boxShadow: "0 16px 40px rgba(25, 11, 18, 0.35)",
                    display: "flex",
                    alignItems: "center",
                    gap: 10,
                  }}
                >
                  <CheckCircle2 size={20} />
                  <span>{submittedNotice}</span>
                </div>
              )}

              {data.questions.length === 0 ? (
                <p style={{ color: "#190b12", fontSize: "1.1rem", fontWeight: 600 }}>
                  All clarification questions have been answered. Thank you!
                </p>
              ) : (
                <form
                  onSubmit={handleSubmit}
                  style={{ display: "flex", flexDirection: "column", gap: "1rem" }}
                >
                  {data.questions.map((q) => (
                    <div
                      key={q.id}
                      style={{
                        background: "rgba(255,249,250,.92)",
                        border: "1.5px solid rgba(127,29,63,.25)",
                        borderRadius: 14,
                        padding: "1.1rem",
                        display: "flex",
                        flexDirection: "column",
                        gap: "0.6rem",
                      }}
                    >
                      <label style={{ fontWeight: 750, color: "#190b12", fontSize: "1.05rem" }}>
                        {q.question}
                      </label>
                      <textarea
                        rows={3}
                        placeholder={q.placeholder || "Type your answer here..."}
                        value={answers[q.id] || ""}
                        onChange={(e) =>
                          setAnswers((prev) => ({ ...prev, [q.id]: e.target.value }))
                        }
                        style={{
                          width: "100%",
                          padding: "0.75rem",
                          borderRadius: 10,
                          border: "1.5px solid rgba(127,29,63,.28)",
                          background: "#fff",
                        }}
                      />
                    </div>
                  ))}
                  <div>
                    <Button type="submit" variant="primary" isLoading={submitting}>
                      Submit Clarification Replies
                    </Button>
                  </div>
                </form>
              )}
            </>
          )}
        </div>
      </main>
    </div>
  );
}

export default function SharedProjectPage() {
  return (
    <Suspense fallback={<p style={{ padding: "2rem" }}>Loading...</p>}>
      <SharedProjectContent />
    </Suspense>
  );
}
