"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { FileText, Moon, Sparkles, Sun } from "lucide-react";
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

const THEME_STORAGE_KEY = "briefready_theme";

export function Header({
  navItems = DEFAULT_NAV_ITEMS,
  badgeLabel = "AI Brief Analyzer",
}: HeaderProps) {
  const [theme, setTheme] = useState<"burgundy" | "midnight">("burgundy");

  useEffect(() => {
    try {
      const saved = localStorage.getItem(THEME_STORAGE_KEY);
      if (saved === "midnight") {
        document.documentElement.dataset.theme = "midnight";
        // eslint-disable-next-line react-hooks/set-state-in-effect
        setTheme("midnight");
      }
    } catch {
      // Ignore storage errors
    }
  }, []);

  function toggleTheme() {
    const next = theme === "burgundy" ? "midnight" : "burgundy";
    setTheme(next);
    if (next === "midnight") {
      document.documentElement.dataset.theme = "midnight";
    } else {
      delete document.documentElement.dataset.theme;
    }
    try {
      localStorage.setItem(THEME_STORAGE_KEY, next);
    } catch {
      // Ignore storage errors
    }
  }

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
          <button
            type="button"
            onClick={toggleTheme}
            className={styles.themeBtn}
            aria-label="Switch color theme"
            title={
              theme === "burgundy"
                ? "Switch to Midnight Indigo theme"
                : "Switch to Burgundy Luxury theme"
            }
          >
            {theme === "burgundy" ? (
              <>
                <Moon size={14} aria-hidden="true" />
                <span>Midnight</span>
              </>
            ) : (
              <>
                <Sun size={14} aria-hidden="true" />
                <span>Burgundy</span>
              </>
            )}
          </button>
          <span className={styles.badge}>
            <Sparkles size={13} aria-hidden="true" />
            <span>{badgeLabel}</span>
          </span>
        </nav>
      </div>
    </header>
  );
}
