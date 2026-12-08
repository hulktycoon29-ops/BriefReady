import type { SampleRequest } from "@/types/brief";
import styles from "./SampleRequestList.module.css";

interface SampleRequestListProps {
  samples: SampleRequest[];
  activeSampleId: string | null;
  disabled?: boolean;
  onSelect: (sample: SampleRequest) => void;
}

export function SampleRequestList({
  samples,
  activeSampleId,
  disabled = false,
  onSelect,
}: SampleRequestListProps) {
  return (
    <div className={styles.wrapper}>
      <span className={styles.heading}>Try a sample client request:</span>
      <div className={styles.list}>
        {samples.map((sample) => {
          const isActive = activeSampleId === sample.id;
          return (
            <button
              key={sample.id}
              type="button"
              disabled={disabled}
              aria-pressed={isActive}
              className={`${styles.chip} ${isActive ? styles.chipActive : ""}`.trim()}
              onClick={() => onSelect(sample)}
            >
              <span className={styles.chipTag}>{sample.tag}</span>
              <span className={styles.chipLabel}>{sample.label}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
