"use client";

import {
  motion,
  useMotionTemplate,
  useScroll,
  useTransform,
} from "framer-motion";
import ReactLenis from "lenis/react";
import { useRef } from "react";
import styles from "./PerspectiveScrollSection.module.css";

export function PerspectiveScrollSection() {
  const targetRef = useRef<HTMLDivElement | null>(null);
  const { scrollYProgress } = useScroll({
    target: targetRef,
  });

  const yMotionValue = useTransform(scrollYProgress, [0, 1], [320, 0]);
  const transform = useMotionTemplate`rotateX(30deg) translateY(${yMotionValue}px) translateZ(10px)`;

  return (
    <ReactLenis root>
      <section
        ref={targetRef}
        className={styles.wrapper}
        aria-label="BriefReady workflow highlight"
      >
        <div className={styles.scrollHint}>
          <span className={styles.scrollLabel}>scroll down to see</span>
        </div>

        <div className={styles.stickyStage}>
          <motion.div style={{ transformStyle: "preserve-3d", transform }} className={styles.perspectiveText}>
            Paste messy client emails, Slack threads, or rough call notes.
            BriefReady extracts confirmed requirements, flags vague phrases,
            surfaces missing scope, generates prioritized clarification
            questions, and builds a client-ready project brief in seconds.
            <div className={styles.fadeOverlay} />
          </motion.div>
        </div>
      </section>
    </ReactLenis>
  );
}
