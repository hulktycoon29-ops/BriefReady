import Link from "next/link";
import { FileText } from "lucide-react";
import styles from "./Footer.module.css";

const LINKS = [
  { label: "Features", href: "#features" },
  { label: "How It Works", href: "#how-it-works" },
  { label: "About", href: "#about" },
  { label: "Analyze Your Project", href: "#analyze" },
];

export function Footer() {
  return (
    <footer className={styles.footer}>
      <div className={styles.inner}>
        <div className={styles.brandCol}>
          <Link href="/" className={styles.brand}>
            <span className={styles.logoMark} aria-hidden="true">
              <FileText size={16} strokeWidth={2.2} />
            </span>
            <span>BriefReady</span>
          </Link>
          <p className={styles.tagline}>Clear requirements. Fewer assumptions. Better project starts.</p>
        </div>
        <nav className={styles.links} aria-label="Footer">
          {LINKS.map((l) => (
            <a key={l.href} href={l.href} className={styles.link}>
              {l.label}
            </a>
          ))}
        </nav>
      </div>
    </footer>
  );
}
