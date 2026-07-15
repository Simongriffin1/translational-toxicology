"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { StatusPanel } from "@/components/StatusPanel";
import { createProject, listProjects, type LoadState } from "@/lib/api";
import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth } from "@/components/AuthProvider";

type ProjectItem = { id: string; name: string };

export default function ProjectsPage() {
  const apiBase = getApiBase();
  const auth = useAppAuth();
  const [state, setState] = useState<LoadState<ProjectItem[]>>({
    kind: "loading",
  });
  const [name, setName] = useState("");
  const [creating, setCreating] = useState(false);

  async function refresh(): Promise<void> {
    setState({ kind: "loading" });
    try {
      const result = await listProjects(apiBase, auth);
      if (result.items.length === 0) {
        setState({ kind: "empty" });
      } else {
        setState({ kind: "ok", data: result.items });
      }
    } catch (error) {
      setState({
        kind: "error",
        message:
          error instanceof Error ? error.message : "Failed to load projects",
      });
    }
  }

  useEffect(() => {
    void refresh();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function onCreate(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setCreating(true);
    try {
      await createProject(apiBase, auth, name.trim() || "Untitled project");
      setName("");
      await refresh();
    } catch (error) {
      setState({
        kind: "error",
        message: error instanceof Error ? error.message : "Create failed",
      });
    } finally {
      setCreating(false);
    }
  }

  return (
    <main className="min-h-screen bg-zinc-950 text-zinc-50 px-6 py-12">
      <div className="mx-auto max-w-3xl space-y-8">
        <header className="space-y-2">
          <p className="text-sm text-teal-300/80">
            <Link href="/" className="underline-offset-2 hover:underline">
              Home
            </Link>
          </p>
          <h1 className="text-3xl font-semibold">Projects</h1>
          <p className="text-zinc-400 text-sm">
            Signed in as: {auth.displayEmail}. Research use only — not clinical
            safety.
          </p>
        </header>

        <form
          onSubmit={onCreate}
          className="flex gap-3 items-end"
          data-testid="project-create-form"
        >
          <label className="flex-1 space-y-1 text-sm">
            <span className="text-zinc-400">New project name</span>
            <input
              className="w-full rounded border border-zinc-700 bg-zinc-900 px-3 py-2"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Liver panel"
            />
          </label>
          <button
            type="submit"
            disabled={creating}
            className="rounded bg-teal-700 px-4 py-2 text-sm font-medium disabled:opacity-50"
          >
            {creating ? "Creating…" : "Create"}
          </button>
        </form>

        <section className="space-y-3" aria-live="polite">
          <StatusPanel
            kind={state.kind === "ok" ? "ok" : state.kind}
            emptyMessage="No projects yet. Create one to add candidates."
            errorMessage={state.kind === "error" ? state.message : undefined}
          >
            {state.kind === "ok" && (
              <ul className="space-y-2">
                {state.data.map((project) => (
                  <li key={project.id}>
                    <Link
                      href={`/projects/${project.id}`}
                      className="block rounded border border-zinc-800 px-4 py-3 hover:border-teal-700"
                      data-testid="project-link"
                    >
                      {project.name}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </StatusPanel>
        </section>
      </div>
    </main>
  );
}
