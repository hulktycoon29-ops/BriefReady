import type { CSSProperties } from "react";
import { FileText, MessageSquare, PenLine, Search, Sparkles } from "lucide-react";
import { Reveal } from "./Reveal";
import styles from "./Sections.module.css";

const STEPS = [
  { icon: PenLine, title: "Describe your project", text: "Paste the client's message or type your rough project description." },
  { icon: Sparkles, title: "AI analyzes requirements", text: "BriefReady separates confirmed details from unclear and missing ones." },
  { icon: Search, title: "Gaps become questions", text: "Missing information is identified and turned into clarification questions." },
  { icon: MessageSquare, title: "Answer the questions", text: "Add the client's replies and the analysis updates with them." },
  { icon: FileText, title: "Get your brief", text: "A structured project brief is generated, ready to review and share." },
];

export function HowItWorks() {
  return (
    <section id="how-it-works" className={`${styles.section} ${styles.tinted}`} aria-labelledby="how-heading">
      <Reveal className={styles.head}>
        <span className={styles.eyebrow}>How it works</span>
        <h2 id="how-heading" className={styles.title}>From rough idea to ready brief in five steps</h2>
      </Reveal>

      <Reveal className={styles.flow}>
        <div className={styles.line} aria-hidden="true" />
        <ol className={styles.steps}>
          {STEPS.map(({ icon: Icon, title, text }, i) => (
            <li key={title} className={styles.step} style={{ "--i": i } as CSSProperties}>
              <span className={styles.stepNode}>
                <Icon size={24} aria-hidden="true" />
                <span className={styles.stepNum}>{i + 1}</span>
              </span>
              <h3 className={styles.stepTitle}>{title}</h3>
              <p className={styles.stepText}>{text}</p>
            </li>
          ))}
        </ol>
      </Reveal>
    </section>
  );
}
