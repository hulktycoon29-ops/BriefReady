import { Header } from "@/components/layout/Header";
import { Footer } from "@/components/layout/Footer";
import { BriefAnalyzer } from "@/components/brief/BriefAnalyzer";
import { CategoryGuide } from "@/components/brief/CategoryGuide";
import { HeroScene } from "@/components/landing/HeroScene";
import { Features } from "@/components/landing/Features";
import { HowItWorks } from "@/components/landing/HowItWorks";
import { Reveal } from "@/components/landing/Reveal";
import styles from "./page.module.css";

export default function HomePage() {
  return (
    <div className={styles.page}>
      <noscript>
        <style>{`[class*="reveal"],[class*="step"]{opacity:1!important;transform:none!important}[class*="line"]{transform:none!important}`}</style>
      </noscript>
      <Header />
      <main>
        <HeroScene />
        <Features />
        <HowItWorks />

        <section id="analyze" className={styles.analyze} aria-labelledby="analyze-heading">
          <span className={styles.orbA} aria-hidden="true" />
          <span className={styles.orbB} aria-hidden="true" />
          <div className={styles.analyzeInner}>
            <Reveal className={styles.analyzeHead}>
              <span className={styles.eyebrow}>Try it now</span>
              <h2 id="analyze-heading" className={styles.heading}>Analyze Your Project</h2>
              <p className={styles.description}>
                Paste a client email, Slack thread or meeting notes. BriefReady shows what is
                confirmed, unclear or missing before you start building.
              </p>
            </Reveal>
            <Reveal delay={100}>
              <BriefAnalyzer />
            </Reveal>
          </div>
        </section>

        <section id="about" className={styles.about} aria-label="About BriefReady">
          <Reveal className={styles.aboutIntro}>
            <span className={styles.eyebrow}>About</span>
            <h2 className={styles.heading}>Clear on what was said. Honest about what was not.</h2>
            <p className={styles.description}>
              BriefReady follows one rule: do not guess. Only details supported by the client&apos;s own
              words count as confirmed. Everything else is flagged so you can ask before you build.
            </p>
          </Reveal>
          <Reveal delay={100}>
            <CategoryGuide />
          </Reveal>
        </section>
      </main>
      <Footer />
    </div>
  );
}
