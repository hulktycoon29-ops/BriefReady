import { Header } from "@/components/layout/Header";
import { BriefAnalyzer } from "@/components/brief/BriefAnalyzer";
import { CategoryGuide } from "@/components/brief/CategoryGuide";
import styles from "./page.module.css";

export default function HomePage() {
  return (
    <div className={styles.page}>
      <Header />
      <main className={styles.main}>
        <section className={styles.hero}>
          <span className={styles.eyebrow}>AI-Powered Project Brief Generator</span>
          <h1 className={styles.heading}>
            From scattered ideas to a brief you can build.
          </h1>
          <p className={styles.description}>
            BriefReady turns unstructured client emails, call notes, and rough
            ideas into an organized project brief—instantly spotting what is
            confirmed, unclear, or missing before you start building.
          </p>
        </section>

        <BriefAnalyzer />
        <CategoryGuide />
      </main>
    </div>
  );
}
