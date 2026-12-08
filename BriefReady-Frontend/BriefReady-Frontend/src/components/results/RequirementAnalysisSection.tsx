import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";
import type { ProjectAnalysisResponse } from "@/types/results";
import styles from "./RequirementAnalysisSection.module.css";

interface RequirementAnalysisSectionProps {
  analysis: ProjectAnalysisResponse;
}

export function RequirementAnalysisSection({
  analysis,
}: RequirementAnalysisSectionProps) {
  const { confirmed, unclear, missing } = analysis;

  return (
    <section id="analysis" className={styles.section} aria-labelledby="analysis-heading">
      <div className={styles.sectionHeader}>
        <h2 id="analysis-heading" className={styles.sectionTitle}>
          Requirement Analysis
        </h2>
        <p className={styles.sectionSubtitle}>
          Every phrase in the client&apos;s message is sorted into confirmed facts, unclear assumptions, and missing essentials.
        </p>
      </div>

      <div className={styles.summaryGrid}>
        <a href="#confirmed-section" className={styles.summaryCard}>
          <div className={styles.summaryTop}>
            <span className={`${styles.pill} ${styles.confirmedTone}`}>
              <span className={`${styles.dot} ${styles.confirmedDot}`} aria-hidden="true" />
              Confirmed
            </span>
            <CheckCircle2 size={18} className={styles.confirmedAccent} aria-hidden="true" />
          </div>
          <span className={styles.summaryCount}>{confirmed.length}</span>
          <span className={styles.summaryCaption}>Clear and ready to scope</span>
        </a>

        <a href="#unclear-section" className={styles.summaryCard}>
          <div className={styles.summaryTop}>
            <span className={`${styles.pill} ${styles.unclearTone}`}>
              <span className={`${styles.dot} ${styles.unclearDot}`} aria-hidden="true" />
              Unclear
            </span>
            <AlertTriangle size={18} className={styles.unclearAccent} aria-hidden="true" />
          </div>
          <span className={styles.summaryCount}>{unclear.length}</span>
          <span className={styles.summaryCaption}>Ambiguous details to clarify</span>
        </a>

        <a href="#missing-section" className={styles.summaryCard}>
          <div className={styles.summaryTop}>
            <span className={`${styles.pill} ${styles.missingTone}`}>
              <span className={`${styles.dot} ${styles.missingDot}`} aria-hidden="true" />
              Missing
            </span>
            <XCircle size={18} className={styles.missingAccent} aria-hidden="true" />
          </div>
          <span className={styles.summaryCount}>{missing.length}</span>
          <span className={styles.summaryCaption}>Essentials not yet specified</span>
        </a>
      </div>

      <div className={styles.buckets}>
        <div id="confirmed-section" className={`${styles.bucket} ${styles.bucketConfirmed}`}>
          <div className={styles.bucketHeader}>
            <div className={styles.bucketTitleGroup}>
              <CheckCircle2 size={18} className={styles.confirmedAccent} aria-hidden="true" />
              <h3 className={styles.bucketTitle}>Confirmed</h3>
            </div>
            <span className={styles.bucketCount}>{confirmed.length} items</span>
          </div>

          {confirmed.length === 0 ? (
            <div className={styles.emptyState}>No confirmed requirements yet.</div>
          ) : (
            <div className={styles.itemList}>
              {confirmed.map((item) => (
                <article key={item.id} className={styles.itemCard}>
                  <div className={styles.itemHeader}>
                    <span className={styles.itemTitle}>{item.title}</span>
                    {item.sourceLabel && (
                      <span className={styles.sourceTag}>{item.sourceLabel}</span>
                    )}
                  </div>
                  <div className={styles.quoteRow}>
                    <span className={styles.quoteLabel}>Supporting phrase:</span>
                    <span className={styles.quote}>&ldquo;{item.supportingPhrase}&rdquo;</span>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>

        <div id="unclear-section" className={`${styles.bucket} ${styles.bucketUnclear}`}>
          <div className={styles.bucketHeader}>
            <div className={styles.bucketTitleGroup}>
              <AlertTriangle size={18} className={styles.unclearAccent} aria-hidden="true" />
              <h3 className={styles.bucketTitle}>Unclear</h3>
            </div>
            <span className={styles.bucketCount}>{unclear.length} items</span>
          </div>

          {unclear.length === 0 ? (
            <div className={styles.emptyState}>
              All previously unclear details have been clarified.
            </div>
          ) : (
            <div className={styles.itemList}>
              {unclear.map((item) => (
                <article key={item.id} className={styles.itemCard}>
                  <span className={styles.itemTitle}>{item.title}</span>
                  <div className={styles.quoteRow}>
                    <span className={styles.quoteLabel}>Supporting phrase:</span>
                    <span className={styles.quote}>&ldquo;{item.supportingPhrase}&rdquo;</span>
                  </div>
                  <p className={styles.explanation}>{item.reason}</p>
                </article>
              ))}
            </div>
          )}
        </div>

        <div id="missing-section" className={`${styles.bucket} ${styles.bucketMissing}`}>
          <div className={styles.bucketHeader}>
            <div className={styles.bucketTitleGroup}>
              <XCircle size={18} className={styles.missingAccent} aria-hidden="true" />
              <h3 className={styles.bucketTitle}>Missing</h3>
            </div>
            <span className={styles.bucketCount}>{missing.length} items</span>
          </div>

          {missing.length === 0 ? (
            <div className={styles.emptyState}>
              No missing requirements remain—all key gaps have been answered.
            </div>
          ) : (
            <div className={styles.itemList}>
              {missing.map((item) => (
                <article key={item.id} className={styles.itemCard}>
                  <span className={styles.itemTitle}>{item.title}</span>
                  <p className={styles.explanation}>{item.explanation}</p>
                </article>
              ))}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
