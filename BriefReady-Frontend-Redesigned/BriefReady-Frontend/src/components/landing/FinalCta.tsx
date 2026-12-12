import { ArrowRight } from "lucide-react";
import { Reveal } from "./Reveal";
import styles from "./Sections.module.css";

export function FinalCta() {
  return (
    <section className={styles.ctaWrap} aria-labelledby="cta-heading">
      <Reveal>
        <div className={styles.cta}>
          <span className={styles.ctaOrb1} aria-hidden="true" />
          <span className={styles.ctaOrb2} aria-hidden="true" />
          <h2 id="cta-heading" className={styles.ctaTitle}>Start Building Smarter.</h2>
          <p className={styles.ctaText}>
            Paste your next client request and see what is confirmed, unclear or missing in seconds.
          </p>
          <a href="#analyze" className={styles.ctaButton}>
            Analyze Your Project <ArrowRight size={17} aria-hidden="true" />
          </a>
        </div>
      </Reveal>
    </section>
  );
}
