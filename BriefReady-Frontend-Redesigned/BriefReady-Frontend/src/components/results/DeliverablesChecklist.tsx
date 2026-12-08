"use client";

import { useState, type FormEvent } from "react";
import { AlertCircle, Plus, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/Button";
import type { DeliverableItem } from "@/types/results";
import styles from "./DeliverablesChecklist.module.css";

interface DeliverablesChecklistProps {
  items: DeliverableItem[];
  onToggle: (id: string) => void;
  onAdd: (label: string) => void;
  onRemove: (id: string) => void;
}

export function DeliverablesChecklist({
  items,
  onToggle,
  onAdd,
  onRemove,
}: DeliverablesChecklistProps) {
  const [newLabel, setNewLabel] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const completedCount = items.filter((item) => item.completed).length;

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = newLabel.trim();

    if (!trimmed) {
      setErrorMessage("Please enter a deliverable before adding it.");
      return;
    }

    onAdd(trimmed);
    setNewLabel("");
    setErrorMessage(null);
  }

  return (
    <section
      id="checklist"
      className={styles.card}
      aria-labelledby="deliverables-heading"
    >
      <div className={styles.header}>
        <div className={styles.titleGroup}>
          <h2 id="deliverables-heading" className={styles.title}>
            Deliverables Checklist
          </h2>
          <p className={styles.subtitle}>
            Includes only deliverables supported by confirmed requirements—no unconfirmed assumptions.
          </p>
        </div>

        <span className={styles.progressPill}>
          {completedCount} of {items.length} completed
        </span>
      </div>

      {items.length === 0 ? (
        <div className={styles.emptyState}>
          No deliverables listed. Add a confirmed deliverable below.
        </div>
      ) : (
        <ul className={styles.list}>
          {items.map((item) => (
            <li
              key={item.id}
              className={`${styles.item} ${
                item.completed ? styles.itemCompleted : ""
              }`.trim()}
            >
              <label className={styles.checkLabel}>
                <input
                  type="checkbox"
                  checked={item.completed}
                  onChange={() => onToggle(item.id)}
                  className={styles.checkbox}
                />
                <span className={styles.itemText}>{item.label}</span>
              </label>

              <div className={styles.itemMeta}>
                <span
                  className={`${styles.sourceBadge} ${
                    item.source === "confirmed"
                      ? styles.sourceConfirmed
                      : styles.sourceCustom
                  }`.trim()}
                >
                  {item.source === "confirmed" ? "Confirmed" : "Custom"}
                </span>

                <button
                  type="button"
                  onClick={() => onRemove(item.id)}
                  className={styles.removeButton}
                  aria-label={`Remove ${item.label}`}
                >
                  <Trash2 size={15} aria-hidden="true" />
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}

      <form onSubmit={handleSubmit} className={styles.addForm}>
        <div className={styles.addRow}>
          <input
            type="text"
            value={newLabel}
            onChange={(event) => {
              setNewLabel(event.target.value);
              if (errorMessage) {
                setErrorMessage(null);
              }
            }}
            placeholder="Add a custom deliverable..."
            aria-label="New deliverable"
            className={styles.addInput}
          />
          <Button type="submit" variant="secondary" size="sm">
            <Plus size={15} aria-hidden="true" />
            <span>Add Deliverable</span>
          </Button>
        </div>
        {errorMessage && (
          <p className={styles.errorText} role="alert">
            <AlertCircle size={14} aria-hidden="true" />
            <span>{errorMessage}</span>
          </p>
        )}
      </form>
    </section>
  );
}
