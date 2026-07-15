import Link from "next/link";
import type { ReactNode } from "react";

type Props = {
  projectId: string;
  title: string;
  subtitle?: string;
  children: ReactNode;
};

const LINKS: Array<{ href: (id: string) => string; label: string }> = [
  { href: (id) => `/projects/${id}`, label: "Overview" },
  { href: (id) => `/projects/${id}/candidates`, label: "Candidates" },
  { href: (id) => `/projects/${id}/evidence`, label: "Evidence" },
  { href: (id) => `/projects/${id}/experiments`, label: "Experiments" },
  { href: (id) => `/projects/${id}/simulations`, label: "Simulations" },
  { href: (id) => `/projects/${id}/simulations/new`, label: "New simulation" },
  { href: (id) => `/projects/${id}/analyses`, label: "Analyses" },
  { href: () => "/admin/models", label: "Models" },
  { href: () => "/admin/audit", label: "Audit" },
];

export function ProjectShell({ projectId, title, subtitle, children }: Props) {
  return (
    <main className="min-h-screen bg-zinc-950 text-zinc-50 px-4 py-8 sm:px-6">
      <div className="mx-auto max-w-5xl space-y-6">
        <header className="space-y-3 border-b border-zinc-800 pb-4">
          <nav
            className="flex flex-wrap gap-x-3 gap-y-1 text-sm text-teal-300/80"
            aria-label="Project"
          >
            <Link href="/projects" className="hover:underline">
              Projects
            </Link>
            {LINKS.map((link) => (
              <Link
                key={link.label}
                href={link.href(projectId)}
                className="hover:underline"
              >
                {link.label}
              </Link>
            ))}
          </nav>
          <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
            {title}
          </h1>
          {subtitle ? (
            <p className="max-w-3xl text-sm text-zinc-400">{subtitle}</p>
          ) : null}
          <p className="text-xs text-amber-200/90">
            Research-use only — not a clinical safety determination. Generated ≠
            observed.
          </p>
        </header>
        {children}
      </div>
    </main>
  );
}
