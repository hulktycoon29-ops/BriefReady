"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Eye, EyeOff, FileText, LogIn, LogOut, Sparkles, UserCheck, X } from "lucide-react";
import {
  getCurrentUser,
  loginUser,
  logoutUser,
  registerUser,
  type AuthUser,
} from "@/lib/workspaceApi";
import {
  AnimatePresence,
  motion,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
} from "motion/react";
import styles from "./Header.module.css";

export interface HeaderNavItem {
  label: string;
  href: string;
}

interface HeaderProps {
  navItems?: HeaderNavItem[];
  /** When set, a badge is shown in place of the "Get Started" button (used on the results dashboard). */
  badgeLabel?: string;
  /** Force the solid (scrolled) header style, for pages that have no dark hero behind the header. */
  solid?: boolean;
}

const DEFAULT_NAV_ITEMS: HeaderNavItem[] = [
  { label: "Home", href: "/" },
  { label: "Features", href: "#features" },
  { label: "How It Works", href: "#how-it-works" },
  { label: "About", href: "#about" },
  { label: "My Projects", href: "/projects" },
];

const SPRING_TRANSITION = {
  type: "spring" as const,
  stiffness: 360,
  damping: 32,
  mass: 0.8,
};

export function Header({ navItems = DEFAULT_NAV_ITEMS, badgeLabel, solid = false }: HeaderProps) {
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  const [activeHref, setActiveHref] = useState<string>(navItems[0]?.href ?? "/");
  const [authUser, setAuthUser] = useState<AuthUser | null>(null);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [authName, setAuthName] = useState("");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [showAuthPassword, setShowAuthPassword] = useState(false);
  const [authError, setAuthError] = useState<string | null>(null);
  const [authLoading, setAuthLoading] = useState(false);
  const prefersReducedMotion = useReducedMotion();

  useEffect(() => {
    void getCurrentUser().then((u) => {
      if (u) setAuthUser(u);
    });
  }, []);

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError(null);
    setAuthLoading(true);
    try {
      const user =
        authMode === "login"
          ? await loginUser(authEmail, authPassword)
          : await registerUser(authName, authEmail, authPassword);
      setAuthUser(user);
      setAuthModalOpen(false);
      setAuthPassword("");
      window.dispatchEvent(new Event("briefready-auth-changed"));
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setAuthLoading(false);
    }
  };

  const handleAuthLogout = async () => {
    await logoutUser();
    setAuthUser(null);
    window.dispatchEvent(new Event("briefready-auth-changed"));
  };
  const { scrollY } = useScroll();

  useMotionValueEvent(scrollY, "change", (latest) => {
    setScrolled(latest > 40);
  });

  // Track active section on scroll for hash links
  useEffect(() => {
    const hashItems = navItems.filter((item) => item.href.startsWith("#"));
    if (hashItems.length === 0) return;

    const sections = hashItems
      .map((item) => ({
        href: item.href,
        el: document.querySelector(item.href),
      }))
      .filter((entry): entry is { href: string; el: Element } => entry.el !== null);

    if (sections.length === 0) return;

    const observer = new IntersectionObserver(
      (entries) => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            const match = sections.find((s) => s.el === entry.target);
            if (match) setActiveHref(match.href);
          }
        }
      },
      { rootMargin: "-35% 0px -55% 0px", threshold: 0 }
    );

    sections.forEach((s) => observer.observe(s.el));
    return () => observer.disconnect();
  }, [navItems]);

  // Reset active to Home when at top of page
  useEffect(() => {
    if (!scrolled && navItems[0]?.href === "/") {
      setActiveHref("/");
    }
  }, [scrolled, navItems]);

  // Close on Escape and lock body scroll when mobile drawer is open
  useEffect(() => {
    if (!open) return;
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const close = () => setOpen(false);

  const spring = prefersReducedMotion ? { duration: 0 } : SPRING_TRANSITION;
  const isCompact = scrolled && !open;

  return (
    <>
      <header
        className={`${styles.header} ${solid || scrolled || open ? styles.solid : ""} ${
          isCompact ? styles.compact : ""
        }`.trim()}
      >
        <motion.div
          className={styles.inner}
          animate={{
            paddingTop: isCompact ? "0.52rem" : "0.85rem",
            paddingBottom: isCompact ? "0.52rem" : "0.85rem",
          }}
          transition={spring}
        >
          <Link href="/" className={styles.brand} onClick={close}>
            <motion.span
              className={styles.logoMark}
              aria-hidden="true"
              animate={{ scale: isCompact ? 0.9 : 1 }}
              transition={spring}
            >
              <FileText size={17} strokeWidth={2.2} />
            </motion.span>
            <motion.span
              animate={{ scale: isCompact ? 0.94 : 1 }}
              transition={spring}
              style={{ transformOrigin: "left center", display: "inline-block" }}
            >
              BriefReady
            </motion.span>
          </Link>

          <nav className={styles.nav} aria-label="Primary">
            {navItems.map((item) => {
              const isActive = activeHref === item.href;
              const content = (
                <>
                  {isActive && (
                    <motion.span
                      layoutId="activeNavPill"
                      className={styles.activePill}
                      transition={spring}
                      aria-hidden="true"
                    />
                  )}
                  <span className={styles.navLabel}>{item.label}</span>
                </>
              );

              return item.href.startsWith("/") ? (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`${styles.navLink} ${isActive ? styles.navLinkActive : ""}`.trim()}
                  onClick={() => setActiveHref(item.href)}
                >
                  {content}
                </Link>
              ) : (
                <a
                  key={item.href}
                  href={item.href}
                  className={`${styles.navLink} ${isActive ? styles.navLinkActive : ""}`.trim()}
                  onClick={() => setActiveHref(item.href)}
                >
                  {content}
                </a>
              );
            })}
          </nav>

          <div className={styles.actions}>
            {authUser ? (
              <>
                <Link
                  href="/projects"
                  className={styles.cta}
                  style={{
                    padding: "0.55rem 1.1rem",
                    fontSize: "1rem",
                  }}
                >
                  My Projects
                </Link>
                <button
                  type="button"
                  className={styles.navLink}
                  onClick={handleAuthLogout}
                  title={`Signed in as ${authUser.email} — Click to sign out`}
                  style={{
                    border: "1px solid rgba(255,255,255,0.28)",
                    background: "rgba(127,29,63,0.18)",
                    color: "inherit",
                    cursor: "pointer",
                    gap: "0.4rem",
                  }}
                >
                  <UserCheck size={15} aria-hidden="true" />
                  <span>{authUser.name.split(" ")[0]}</span>
                  <LogOut size={14} aria-hidden="true" />
                </button>
              </>
            ) : (
              <button
                type="button"
                className={styles.cta}
                onClick={() => {
                  setAuthError(null);
                  setAuthModalOpen(true);
                }}
                style={{
                  border: 0,
                  cursor: "pointer",
                  gap: "0.45rem",
                  padding: "0.7rem 1.4rem",
                  fontSize: "1.15rem",
                }}
              >
                <LogIn size={17} aria-hidden="true" />
                <span>Sign In</span>
              </button>
            )}
            {badgeLabel ? (
              <span className={styles.badge}>
                <Sparkles size={14} aria-hidden="true" />
                <span>{badgeLabel}</span>
              </span>
            ) : (
              <motion.a
                href="#analyze"
                className={styles.cta}
                whileHover={prefersReducedMotion ? undefined : { y: -1, scale: 1.02 }}
                whileTap={prefersReducedMotion ? undefined : { scale: 0.98 }}
                transition={spring}
              >
                Get Started
              </motion.a>
            )}

            <button
              type="button"
              className={styles.menuButton}
              aria-label={open ? "Close menu" : "Open menu"}
              aria-expanded={open}
              aria-controls="mobile-nav"
              onClick={() => setOpen((v) => !v)}
            >
              <span className={styles.hamburger} aria-hidden="true">
                <motion.span
                  className={styles.bar}
                  animate={open ? { rotate: 45, y: 6 } : { rotate: 0, y: 0 }}
                  transition={spring}
                />
                <motion.span
                  className={styles.bar}
                  animate={open ? { opacity: 0, scaleX: 0 } : { opacity: 1, scaleX: 1 }}
                  transition={prefersReducedMotion ? { duration: 0 } : { duration: 0.15 }}
                />
                <motion.span
                  className={styles.bar}
                  animate={open ? { rotate: -45, y: -6 } : { rotate: 0, y: 0 }}
                  transition={spring}
                />
              </span>
            </button>
          </div>
        </motion.div>
      </header>

      <AnimatePresence>
        {open && (
          <>
            <motion.div
              className={styles.backdrop}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={prefersReducedMotion ? { duration: 0 } : { duration: 0.22 }}
              onClick={close}
              aria-hidden="true"
            />
            <motion.div
              id="mobile-nav"
              role="dialog"
              aria-modal="true"
              aria-label="Mobile navigation"
              className={styles.drawer}
              initial={prefersReducedMotion ? { opacity: 0 } : { x: "100%" }}
              animate={prefersReducedMotion ? { opacity: 1 } : { x: 0 }}
              exit={prefersReducedMotion ? { opacity: 0 } : { x: "100%" }}
              transition={spring}
            >
              <div className={styles.drawerHeader}>
                <span className={styles.drawerTitle}>Menu</span>
              </div>

              <nav className={styles.drawerNav} aria-label="Mobile">
                {navItems.map((item, index) => {
                  const isActive = activeHref === item.href;
                  const delay = prefersReducedMotion ? 0 : 0.05 + index * 0.05;

                  return (
                    <motion.div
                      key={item.href}
                      initial={prefersReducedMotion ? { opacity: 1 } : { opacity: 0, x: 18 }}
                      animate={{ opacity: 1, x: 0 }}
                      exit={prefersReducedMotion ? { opacity: 0 } : { opacity: 0, x: 12 }}
                      transition={{ ...spring, delay }}
                    >
                      {item.href.startsWith("/") ? (
                        <Link
                          href={item.href}
                          className={`${styles.panelLink} ${isActive ? styles.panelLinkActive : ""}`.trim()}
                          onClick={() => {
                            setActiveHref(item.href);
                            close();
                          }}
                        >
                          {item.label}
                        </Link>
                      ) : (
                        <a
                          href={item.href}
                          className={`${styles.panelLink} ${isActive ? styles.panelLinkActive : ""}`.trim()}
                          onClick={() => {
                            setActiveHref(item.href);
                            close();
                          }}
                        >
                          {item.label}
                        </a>
                      )}
                    </motion.div>
                  );
                })}
              </nav>

              {!badgeLabel && (
                <motion.div
                  className={styles.drawerFooter}
                  initial={prefersReducedMotion ? { opacity: 1 } : { opacity: 0, y: 12 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  transition={{ ...spring, delay: prefersReducedMotion ? 0 : 0.25 }}
                >
                  <a href="#analyze" className={styles.panelCta} onClick={close}>
                    Get Started
                  </a>
                </motion.div>
              )}
            </motion.div>
          </>
        )}
      </AnimatePresence>

      {authModalOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Sign in or register"
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 120,
            background: "rgba(25, 11, 18, 0.55)",
            backdropFilter: "blur(6px)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: "1rem",
          }}
          onClick={() => setAuthModalOpen(false)}
        >
          <div
            style={{
              width: "100%",
              maxWidth: 420,
              background: "linear-gradient(145deg, rgba(255,241,245,0.98), rgba(246,214,224,0.96))",
              border: "3px solid rgba(127,29,63,0.4)",
              borderRadius: 20,
              padding: "1.6rem",
              boxShadow: "0 24px 60px rgba(25,11,18,0.35)",
              display: "flex",
              flexDirection: "column",
              gap: "1rem",
              color: "#190b12",
            }}
            onClick={(e) => e.stopPropagation()}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h2 style={{ fontSize: "1.45rem", fontWeight: 800, margin: 0 }}>
                {authMode === "login" ? "Sign in to BriefReady" : "Create Account"}
              </h2>
              <button
                type="button"
                aria-label="Close modal"
                onClick={() => setAuthModalOpen(false)}
                style={{
                  background: "transparent",
                  border: 0,
                  color: "#5c1330",
                  cursor: "pointer",
                  padding: 4,
                }}
              >
                <X size={20} />
              </button>
            </div>
            <form
              onSubmit={handleAuthSubmit}
              style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}
            >
              {authMode === "register" && (
                <input
                  type="text"
                  required
                  minLength={2}
                  placeholder="Full name"
                  value={authName}
                  onChange={(e) => setAuthName(e.target.value)}
                  style={{
                    padding: "0.7rem 0.9rem",
                    borderRadius: 10,
                    border: "1.5px solid rgba(127,29,63,0.3)",
                    background: "#fff",
                  }}
                />
              )}
              <input
                type="email"
                required
                placeholder="Email address"
                value={authEmail}
                onChange={(e) => setAuthEmail(e.target.value)}
                style={{
                  padding: "0.7rem 0.9rem",
                  borderRadius: 10,
                  border: "1.5px solid rgba(127,29,63,0.3)",
                  background: "#fff",
                }}
              />
              <div style={{ position: "relative", display: "flex", alignItems: "center" }}>
                <input
                  type={showAuthPassword ? "text" : "password"}
                  required
                  minLength={8}
                  placeholder="Password (min 8 chars)"
                  value={authPassword}
                  onChange={(e) => setAuthPassword(e.target.value)}
                  style={{
                    width: "100%",
                    padding: "0.7rem 2.5rem 0.7rem 0.9rem",
                    borderRadius: 10,
                    border: "1.5px solid rgba(127,29,63,0.3)",
                    background: "#fff",
                  }}
                />
                <button
                  type="button"
                  onClick={() => setShowAuthPassword((v) => !v)}
                  aria-label={showAuthPassword ? "Hide password" : "Show password"}
                  style={{
                    position: "absolute",
                    right: 10,
                    background: "transparent",
                    border: 0,
                    color: "#5c1330",
                    cursor: "pointer",
                  }}
                >
                  {showAuthPassword ? <EyeOff size={18} /> : <Eye size={18} />}
                </button>
              </div>
              {authError && (
                <p style={{ color: "#7f1d3f", fontWeight: 700, fontSize: "0.92rem", margin: 0 }}>
                  {authError}
                </p>
              )}
              <button
                type="submit"
                disabled={authLoading}
                style={{
                  padding: "0.75rem 1.2rem",
                  borderRadius: 999,
                  border: 0,
                  background: "#5c1330",
                  color: "#fff9fa",
                  fontWeight: 700,
                  fontSize: "1rem",
                  cursor: "pointer",
                }}
              >
                {authLoading ? "Please wait..." : authMode === "login" ? "Sign In" : "Create Account"}
              </button>
              <button
                type="button"
                onClick={() => {
                  setAuthError(null);
                  setAuthMode(authMode === "login" ? "register" : "login");
                }}
                style={{
                  background: "transparent",
                  border: 0,
                  color: "#5c1330",
                  fontWeight: 700,
                  cursor: "pointer",
                  textAlign: "left",
                }}
              >
                {authMode === "login"
                  ? "Need an account? Register"
                  : "Already have an account? Sign in"}
              </button>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
