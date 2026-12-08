import { AlertTriangle, CheckCircle2, XCircle } from "lucide-react";
import { ANALYSIS_CATEGORIES } from "@/data/briefContent";
import type { AnalysisCategoryId } from "@/types/brief";
import styles from "./CategoryGuide.module.css";

const CATEGORY_STYLES: Record<
  AnalysisCategoryId,
  {
    pillClass: string;
    dotClass: string;
    iconClass: string;
    Icon: typeof CheckCircle2;
  }
> = {
  confirmed: {
    pillClass: styles.confirmedPill,
    dotClass: styles.confirmedDot,
    iconClass: styles.confirmedIcon,
    Icon: CheckCircle2,
  },
  unclear: {
    pillClass: styles.unclearPill,
    dotClass: styles.unclearDot,
    iconClass: styles.unclearIcon,
    Icon: AlertTriangle,
  },
  missing: {
    pillClass: styles.missingPill,
    dotClass: styles.missingDot,
    iconClass: styles.missingIcon,
    Icon: XCircle,
  },
};

export function CategoryGuide() {
  return (
    <section id="categories" className={styles.section} aria-labelledby="categories-heading">
      <div className={styles.header}>
        <h2 id="categories-heading" className={styles.heading}>
          How BriefReady categorizes every request
        </h2>
        <p className={styles.subheading}>
          Every incoming message is organized into three actionable buckets so you know exactly what to confirm before quoting.
        </p>
      </div>

      <div className={styles.grid}>
        {ANALYSIS_CATEGORIES.map((category) => {
          const { pillClass, dotClass, iconClass, Icon } = CATEGORY_STYLES[category.id];

          return (
            <article key={category.id} className={styles.card}>
              <div className={styles.cardTop}>
                <span className={`${styles.pill} ${pillClass}`}>
                  <span className={`${styles.dot} ${dotClass}`} aria-hidden="true" />
                  {category.title}
                </span>
                <Icon size={18} className={iconClass} aria-hidden="true" />
              </div>
              <p className={styles.summary}>{category.summary}</p>
              <p className={styles.example}>{category.example}</p>
            </article>
          );
        })}
      </div>
    </section>
  );
}
