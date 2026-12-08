import Link from "next/link";
import { FileText, Sparkles } from "lucide-react";
import styles from "./Header.module.css";

export interface HeaderNavItem {
  label: string;
  href: string;
}

interface HeaderProps {
  navItems?: HeaderNavItem[];
  badgeLabel?: string;
}

const DEFAULT_NAV_ITEMS: HeaderNavItem[] = [
  { label: "How it works", href: "#categories" },
];

export function Header({
  navItems = DEFAULT_NAV_ITEMS,
  badgeLabel = "AI Brief Analyzer",
}: HeaderProps) {
  return (
    <header className={styles.header}>
      <div className={styles.inner}>
        <Link href="/" className={styles.brand}>
          <span className={styles.logoMark} aria-hidden="true">
            <FileText size={17} strokeWidth={2.2} />
          </span>
          <span>BriefReady</span>
        </Link>

        <nav className={styles.nav} aria-label="Primary">
          {navItems.map((item) =>
            item.href.startsWith("/") ? (
              <Link key={item.href} href={item.href} className={styles.navLink}>
                {item.label}
              </Link>
            ) : (
              <a key={item.href} href={item.href} className={styles.navLink}>
                {item.label}
              </a>
            )
          )}
          <span className={styles.badge}>
            <Sparkles size={13} className={styles.badgeIcon} aria-hidden="true" />
            <span>{badgeLabel}</span>
          </span>
        </nav>
      </div>
    </header>
  );
}
