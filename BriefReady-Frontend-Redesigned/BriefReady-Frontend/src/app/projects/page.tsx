"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { FolderOpen, LogOut, Trash2, UserCheck } from "lucide-react";
import { Header } from "@/components/layout/Header";
import { Button } from "@/components/ui/Button";
import {
  deleteSavedProject,
  getCurrentUser,
  getSavedProject,
  loginUser,
  logoutUser,
  listSavedProjects,
  registerUser,
  type AuthUser,
  type SavedProjectSummary,
} from "@/lib/workspaceApi";

export default function ProjectsPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [projects, setProjects] = useState<SavedProjectSummary[]>([]);

  const loadWorkspace = async () => {
    setLoading(true);
    try {
      const me = await getCurrentUser();
      setUser(me);
      if (me) {
        const list = await listSavedProjects();
        setProjects(list);
      }
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadWorkspace();
  }, []);

  const handleAuth = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const authed =
        mode === "login"
          ? await loginUser(email, password)
          : await registerUser(name, email, password);
      setUser(authed);
      const list = await listSavedProjects();
      setProjects(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    }
  };

  const handleOpenProject = async (id: string) => {
    try {
      const detail = await getSavedProject(id);
      sessionStorage.setItem(
        "briefready_latest_analysis",
        JSON.stringify({
          projectId: detail.id,
          originalRequest: detail.originalRequest,
          analysis: detail.analysis,
          brief: detail.brief,
          deliverables: detail.deliverables,
          plan: detail.plan,
          baseline: detail.baseline,
          currentVersion: detail.currentVersion,
        })
      );
      router.push("/results");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not open project.");
    }
  };

  const handleDelete = async (id: string) => {
    if (!window.confirm("Delete this saved project?")) return;
    await deleteSavedProject(id);
    setProjects((prev) => prev.filter((p) => p.id !== id));
  };

  const handleLogout = async () => {
    await logoutUser();
    setUser(null);
    setProjects([]);
  };

  return (
    <div
      style={{
        minHeight: "100vh",
        background: "linear-gradient(180deg, #fceef2, #f5d8e2 45%, #fceef2)",
      }}
    >
      <Header solid badgeLabel="Saved Projects" />
      <main style={{ maxWidth: 960, margin: "0 auto", padding: "7rem 1.5rem 4rem" }}>
        <div
          style={{
            background: "linear-gradient(145deg, rgba(246,214,224,.94), rgba(235,188,204,.9))",
            border: "3px solid rgba(127,29,63,.38)",
            borderRadius: 20,
            padding: "1.8rem",
            display: "flex",
            flexDirection: "column",
            gap: "1.25rem",
          }}
        >
          {loading ? (
            <p style={{ color: "#190b12", fontWeight: 600 }}>Loading workspace...</p>
          ) : !user ? (
            <>
              <h1 style={{ fontSize: "2rem", fontWeight: 800, color: "#190b12" }}>
                {mode === "login" ? "Sign in to BriefReady" : "Create your BriefReady account"}
              </h1>
              <p style={{ color: "#3b1b28", fontSize: "1.05rem" }}>
                Save analyzed briefs, track versions, and share secure clarification links with clients.
              </p>
              <form
                onSubmit={handleAuth}
                style={{ display: "flex", flexDirection: "column", gap: "0.85rem", maxWidth: 420 }}
              >
                {mode === "register" && (
                  <input
                    type="text"
                    required
                    placeholder="Full name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    style={{
                      padding: "0.75rem 1rem",
                      borderRadius: 10,
                      border: "1.5px solid rgba(127,29,63,.3)",
                      background: "#fff",
                    }}
                  />
                )}
                <input
                  type="email"
                  required
                  placeholder="Email address"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  style={{
                    padding: "0.75rem 1rem",
                    borderRadius: 10,
                    border: "1.5px solid rgba(127,29,63,.3)",
                    background: "#fff",
                  }}
                />
                <input
                  type="password"
                  required
                  minLength={8}
                  placeholder="Password (min 8 chars)"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  style={{
                    padding: "0.75rem 1rem",
                    borderRadius: 10,
                    border: "1.5px solid rgba(127,29,63,.3)",
                    background: "#fff",
                  }}
                />
                {error && <p style={{ color: "#7f1d3f", fontWeight: 700 }}>{error}</p>}
                <div style={{ display: "flex", gap: "0.75rem", alignItems: "center" }}>
                  <Button type="submit" variant="primary">
                    {mode === "login" ? "Sign In" : "Create Account"}
                  </Button>
                  <button
                    type="button"
                    onClick={() => setMode(mode === "login" ? "register" : "login")}
                    style={{
                      background: "transparent",
                      border: 0,
                      color: "#5c1330",
                      fontWeight: 700,
                      cursor: "pointer",
                    }}
                  >
                    {mode === "login" ? "Need an account? Register" : "Already have an account? Sign in"}
                  </button>
                </div>
              </form>
            </>
          ) : (
            <>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  flexWrap: "wrap",
                  gap: "1rem",
                }}
              >
                <div>
                  <h1 style={{ fontSize: "2rem", fontWeight: 800, color: "#190b12" }}>
                    <UserCheck size={22} style={{ display: "inline", marginRight: 8 }} />
                    {user.name}&apos;s Saved Projects
                  </h1>
                  <p style={{ color: "#3b1b28" }}>{user.email}</p>
                </div>
                <div style={{ display: "flex", gap: "0.75rem" }}>
                  <Link
                    href="/#analyze"
                    style={{
                      padding: "0.65rem 1.2rem",
                      borderRadius: 999,
                      background: "#5c1330",
                      color: "#fff9fa",
                      fontWeight: 700,
                    }}
                  >
                    + New Analysis
                  </Link>
                  <Button variant="secondary" onClick={handleLogout}>
                    <LogOut size={16} /> Sign Out
                  </Button>
                </div>
              </div>

              {projects.length === 0 ? (
                <p style={{ color: "#24131a", fontSize: "1.05rem" }}>
                  No saved projects yet. Analyze a project on the home page and click &ldquo;Save Project&rdquo; on the results dashboard.
                </p>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
                  {projects.map((p) => (
                    <div
                      key={p.id}
                      style={{
                        background: "rgba(255,249,250,.92)",
                        border: "1.5px solid rgba(127,29,63,.25)",
                        borderRadius: 14,
                        padding: "1.1rem 1.25rem",
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        gap: "1rem",
                        flexWrap: "wrap",
                      }}
                    >
                      <div>
                        <strong style={{ fontSize: "1.15rem", color: "#190b12" }}>{p.title}</strong>
                        <div style={{ fontSize: "0.92rem", color: "#3b1b28", marginTop: 4 }}>
                          Version {p.currentVersion} • Status: {p.status} • Updated{" "}
                          {new Date(p.updatedAt).toLocaleDateString()}
                        </div>
                      </div>
                      <div style={{ display: "flex", gap: "0.6rem" }}>
                        <Button variant="primary" onClick={() => handleOpenProject(p.id)}>
                          <FolderOpen size={15} /> Open
                        </Button>
                        <Button variant="secondary" onClick={() => handleDelete(p.id)}>
                          <Trash2 size={15} /> Delete
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </main>
    </div>
  );
}
