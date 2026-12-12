"use client";

import { useEffect, useId, useRef, useState } from "react";
import { Check, Copy, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { copyToClipboard } from "@/lib/clipboard";
import { formatFinalBriefText } from "@/lib/briefFormatters";
import type { BriefFieldKey, EditableBrief } from "@/types/results";
import styles from "./EditableBriefCard.module.css";

interface EditableBriefCardProps {
  brief: EditableBrief;
  editedKeys: Set<BriefFieldKey>;
  onChangeField: (key: BriefFieldKey, value: string) => void;
  onResetToAnalysis: () => void;
}

interface FieldConfig {
  key: BriefFieldKey;
  label: string;
  multiline?: boolean;
  fullSpan?: boolean;
}

const FIELD_CONFIGS: FieldConfig[] = [
  {
    key: "projectOverview",
    label: "Project overview",
    multiline: true,
    fullSpan: true,
  },
  {
    key: "projectDomain",
    label: "Project domain",
  },
  {
    key: "timeline",
    label: "Timeline",
  },
  {
    key: "pages",
    label: "Pages",
    multiline: true,
  },
  {
    key: "features",
    label: "Features",
    multiline: true,
  },
  {
    key: "designPreferences",
    label: "Design preferences",
    multiline: true,
  },
  {
    key: "contentResponsibilities",
    label: "Content and image responsibilities",
    multiline: true,
  },
];

export function EditableBriefCard({
  brief,
  editedKeys,
  onChangeField,
  onResetToAnalysis,
}: EditableBriefCardProps) {
  const baseId = useId();
  const [copied, setCopied] = useState(false);
  const copyTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current) {
        clearTimeout(copyTimerRef.current);
      }
    };
  }, []);

  async function handleCopyBrief() {
    const ok = await copyToClipboard(formatFinalBriefText(brief));
    if (ok) {
      setCopied(true);
      if (copyTimerRef.current) {
        clearTimeout(copyTimerRef.current);
      }
      copyTimerRef.current = setTimeout(() => setCopied(false), 2000);
    }
  }

  return (
    <section id="brief" className={styles.card} aria-labelledby="brief-heading">
      <div className={styles.header}>
        <div className={styles.titleGroup}>
          <h2 id="brief-heading" className={styles.title}>
            Editable Project Brief
          </h2>
          <p className={styles.subtitle}>
            Built strictly from confirmed facts. Edit any field directly or copy the structured brief.
          </p>
        </div>

        <div className={styles.actions}>
          {editedKeys.size > 0 && (
            <Button variant="secondary" size="sm" onClick={onResetToAnalysis}>
              <RotateCcw size={14} aria-hidden="true" />
              <span>Sync from Analysis</span>
            </Button>
          )}
          <Button variant="primary" size="sm" onClick={handleCopyBrief}>
            {copied ? (
              <>
                <Check size={14} aria-hidden="true" />
                <span>Copied Brief</span>
              </>
            ) : (
              <>
                <Copy size={14} aria-hidden="true" />
                <span>Copy Final Brief</span>
              </>
            )}
          </Button>
        </div>
      </div>

      <div className={styles.fieldsGrid}>
        {FIELD_CONFIGS.map((field) => {
          const inputId = `${baseId}-${field.key}`;
          const value = brief[field.key];
          const isUnresolved = value.trim().toLowerCase() === "to be confirmed";
          const isEdited = editedKeys.has(field.key);

          return (
            <div
              key={field.key}
              className={`${styles.fieldGroup} ${field.fullSpan ? styles.fullSpan : ""}`.trim()}
            >
              <div className={styles.fieldLabelRow}>
                <label htmlFor={inputId} className={styles.fieldLabel}>
                  {field.label}
                </label>
                {isEdited ? (
                  <span className={styles.editedBadge}>Edited</span>
                ) : isUnresolved ? (
                  <span className={styles.tbcBadge}>Unresolved</span>
                ) : null}
              </div>

              {field.multiline ? (
                <textarea
                  id={inputId}
                  value={value}
                  onChange={(event) => onChangeField(field.key, event.target.value)}
                  className={`${styles.textarea} ${
                    isUnresolved ? styles.unresolvedField : ""
                  }`.trim()}
                />
              ) : (
                <input
                  id={inputId}
                  type="text"
                  value={value}
                  onChange={(event) => onChangeField(field.key, event.target.value)}
                  className={`${styles.input} ${
                    isUnresolved ? styles.unresolvedField : ""
                  }`.trim()}
                />
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
