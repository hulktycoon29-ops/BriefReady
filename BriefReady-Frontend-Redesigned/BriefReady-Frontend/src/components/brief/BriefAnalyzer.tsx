"use client";

import { useEffect, useId, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, CheckCircle2, Loader2, LogIn, RotateCcw, Sparkles, Upload } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { SAMPLE_REQUESTS } from "@/data/briefContent";
import { analyzeProjectRequest } from "@/lib/briefApi";
import { getCurrentUser, processUploadedInput } from "@/lib/workspaceApi";
import type { SampleRequest } from "@/types/brief";
import { SampleRequestList } from "./SampleRequestList";
import styles from "./BriefAnalyzer.module.css";

const MIN_CHARACTERS = 20;
const MAX_CHARACTERS = 20000;
const ANALYSIS_STORAGE_KEY = "briefready_latest_analysis";

export function BriefAnalyzer() {
  const router = useRouter();
  const textareaId = useId();

  const [requestText, setRequestText] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [analysisReadyNotice, setAnalysisReadyNotice] = useState<string | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [detectedLangNotice, setDetectedLangNotice] = useState<string | null>(null);
  const [isSignedIn, setIsSignedIn] = useState<boolean | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    const syncAuth = () => {
      void getCurrentUser().then((u) => setIsSignedIn(Boolean(u)));
    };
    syncAuth();
    window.addEventListener("briefready-auth-changed", syncAuth);
    return () => window.removeEventListener("briefready-auth-changed", syncAuth);
  }, []);

  const handleFileUpload = async (file: File | undefined) => {
    if (!file) return;
    setIsUploading(true);
    setErrorMessage(null);
    setDetectedLangNotice(null);
    try {
      const result = await processUploadedInput(file);
      const clipped = result.normalizedText.slice(0, MAX_CHARACTERS);
      handleTextChange(clipped);
      if (result.wasTranslated) {
        setDetectedLangNotice(
          `Detected ${result.detectedLanguage} (${result.inputType}) — normalized to English for analysis.`
        );
      } else {
        setDetectedLangNotice(
          `Extracted from ${result.inputType.toUpperCase()} (${result.detectedLanguage}).`
        );
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : "Could not process uploaded file.");
    } finally {
      setIsUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const characterCount = requestText.length;
  const trimmedLength = requestText.trim().length;
  const activeSample =
    SAMPLE_REQUESTS.find((sample) => sample.text === requestText)?.id ?? null;

  function handleTextChange(value: string) {
    setRequestText(value);
    if (errorMessage) {
      setErrorMessage(null);
    }
    if (analysisReadyNotice) {
      setAnalysisReadyNotice(null);
    }
  }

  function handleSelectSample(sample: SampleRequest) {
    setRequestText(sample.text);
    setErrorMessage(null);
    setAnalysisReadyNotice(null);
  }

  function handleClear() {
    setRequestText("");
    setErrorMessage(null);
    setAnalysisReadyNotice(null);
  }

  async function handleAnalyze() {
    if (trimmedLength === 0) {
      setErrorMessage("Please paste a client project request or choose a sample below.");
      setAnalysisReadyNotice(null);
      return;
    }

    if (trimmedLength < MIN_CHARACTERS) {
      setErrorMessage(
        `Please enter at least ${MIN_CHARACTERS} characters so BriefReady has enough detail to analyze.`
      );
      setAnalysisReadyNotice(null);
      return;
    }

    setErrorMessage(null);
    setAnalysisReadyNotice(null);
    setIsAnalyzing(true);

    try {
      const analysis = await analyzeProjectRequest(requestText);
      sessionStorage.setItem(
        ANALYSIS_STORAGE_KEY,
        JSON.stringify({
          originalRequest: requestText.trim(),
          analysis,
        })
      );
      router.push("/results");
    } catch (error) {
      const message =
        error instanceof Error
          ? error.message
          : "Unable to analyze the request right now. Please try again.";
      setErrorMessage(message);
    } finally {
      setIsAnalyzing(false);
    }
  }

  return (
    <section className={styles.card} aria-label="Project brief analyzer">
      <div className={styles.textareaGroup}>
        <div className={styles.labelRow}>
          <label htmlFor={textareaId} className={styles.label}>
            Client project request
          </label>
          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.docx,.eml,.txt,.mp3,.wav,.m4a,.ogg,.webm,.mp4,.mpeg,.flac"
              style={{ display: "none" }}
              onChange={(e) => handleFileUpload(e.target.files?.[0])}
            />
            <Button
              type="button"
              variant="primary"
              isLoading={isUploading}
              onClick={() => fileInputRef.current?.click()}
              disabled={isAnalyzing || isUploading}
              className={styles.analyzeBtn}
            >
              <Upload size={17} aria-hidden="true" />
              <span>{isUploading ? "Processing..." : "Upload PDF / DOCX / EML / Audio"}</span>
            </Button>
            {characterCount > 0 && (
              <button
                type="button"
                className={styles.clearButton}
                onClick={handleClear}
                disabled={isAnalyzing}
              >
                <RotateCcw size={13} aria-hidden="true" />
                <span>Clear</span>
              </button>
            )}
          </div>
        </div>

        <textarea
          id={textareaId}
          className={`${styles.textarea} ${errorMessage ? styles.textareaError : ""}`.trim()}
          placeholder="Paste a client email, Slack thread, or meeting notes here... (e.g. goals, deliverables, timeline, budget)"
          value={requestText}
          onChange={(e) => handleTextChange(e.target.value)}
          maxLength={MAX_CHARACTERS}
          disabled={isAnalyzing}
          aria-invalid={Boolean(errorMessage)}
        />

        <div className={styles.metaRow}>
          <span className={styles.hintText}>
            Minimum {MIN_CHARACTERS} characters for an accurate brief breakdown
          </span>
          <span
            className={`${styles.charCounter} ${
              trimmedLength >= MIN_CHARACTERS ? styles.charCounterReady : ""
            }`.trim()}
            aria-live="polite"
          >
            {characterCount.toLocaleString()} / {MAX_CHARACTERS.toLocaleString()} characters
          </span>
        </div>
      </div>

      {errorMessage && (
        <div className={styles.errorBox} role="alert">
          <AlertCircle size={17} aria-hidden="true" />
          <span>{errorMessage}</span>
        </div>
      )}

      {detectedLangNotice && (
        <div className={styles.statusBox} role="status">
          <CheckCircle2 size={18} className={styles.statusIcon} aria-hidden="true" />
          <span>{detectedLangNotice}</span>
        </div>
      )}

      {analysisReadyNotice && (
        <div className={styles.statusBox} role="status">
          <CheckCircle2 size={18} className={styles.statusIcon} aria-hidden="true" />
          <span>{analysisReadyNotice}</span>
        </div>
      )}

      {isAnalyzing && (
        <div className={styles.analysisLoading} role="status" aria-live="polite">
          <span className={styles.loadingOrb} aria-hidden="true" />
          <div className={styles.loadingCopy}>
            <strong>BriefReady is analyzing your project</strong>
            <span>Reviewing the description and identifying requirements. This can take a few moments.</span>
          </div>
          <span className={styles.loadingTrack} aria-hidden="true"><span /></span>
        </div>
      )}

      <div className={styles.footer}>
        <span className={styles.footerNote}>
          {isSignedIn === false
            ? "Sign in to analyze your project and save it to your account."
            : "Paste your text or upload a file and inspect gaps in seconds."}
        </span>
        {isSignedIn === false ? (
          <Link href="/projects" className={styles.analyzeBtn} style={{ display: "inline-flex", alignItems: "center", gap: "0.5rem", background: "#5c1330", color: "#fff9fa", borderRadius: 999, fontWeight: 700 }}>
            <LogIn size={18} aria-hidden="true" />
            <span>Sign In to Analyze</span>
          </Link>
        ) : (
          <Button
            variant="primary"
            isLoading={isAnalyzing}
            onClick={handleAnalyze}
            className={styles.analyzeBtn}
          >
            {isAnalyzing ? (
              <>
                <Loader2 size={17} className={styles.spinner} aria-hidden="true" />
                <span>Analyzing Request...</span>
              </>
            ) : (
              <>
                <Sparkles size={17} aria-hidden="true" />
                <span>Analyze Request</span>
              </>
            )}
          </Button>
        )}
      </div>
    </section>
  );
}
