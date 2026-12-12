import { FileText, ListChecks, MessageSquare, Search, Sparkles } from "lucide-react";
import { Reveal } from "./Reveal";
import { TiltCard } from "./TiltCard";
import styles from "./Sections.module.css";

const FEATURES = [
  {
    icon: Sparkles,
    title: "AI-powered requirement analysis",
    text: "Reads a client email, thread or call notes and sorts every detail into Confirmed, Unclear and Missing.",
    span: "third",
  },
  {
    icon: Search,
    title: "Missing information detection",
    text: "Spots the essentials the client never mentioned, such as timeline, budget, success metrics or the decision-maker.",
    span: "third",
  },
  {
    icon: MessageSquare,
    title: "Smart clarification questions",
    text: "Generates targeted questions for each gap so you ask the right things first, in one clear message.",
    span: "third",
  },
  {
    icon: FileText,
    title: "Structured project brief generation",
    text: "Answer the questions and BriefReady rebuilds the analysis into a clean, structured brief you can copy and share.",
    span: "half",
  },
  {
    icon: ListChecks,
    title: "Deliverables checklist",
    text: "Every deliverable the client named is gathered in one checklist, so nothing slips between the email and the build.",
    span: "half",
  },
] as const;

export function Features() {
  return (
    <section id="features" className={`${styles.section} ${styles.burgundySection}`} aria-labelledby="features-heading">
      <Reveal className={styles.head}>
        <span className={styles.eyebrow}>Features</span>
        <h2 id="features-heading" className={styles.title}>
          Everything a vague request is missing
        </h2>
        <p className={styles.lead}>
          From the first rough message to a brief you can build from, BriefReady keeps
          what was said separate from what still needs asking.
        </p>
      </Reveal>

      <div className={styles.featureGrid}>
        {FEATURES.map(({ icon: Icon, title, text, span }, i) => (
          <Reveal key={title} className={span === "third" ? styles.third : styles.half} delay={i * 80}>
            <TiltCard>
              <span className={styles.iconBadge}>
                <Icon size={22} aria-hidden="true" />
              </span>
              <h3 className={styles.cardTitle}>{title}</h3>
              <p className={styles.cardText}>{text}</p>
            </TiltCard>
          </Reveal>
        ))}
      </div>
    </section>
  );
}
