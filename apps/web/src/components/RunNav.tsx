import Link from "next/link";

type Props = {
  projectId: string;
  runId: string;
  runMode?: string;
};

const SECTIONS = [
  { path: "", label: "Summary" },
  { path: "/qc", label: "QC" },
  { path: "/expression", label: "Expression" },
  { path: "/pathways", label: "Pathways" },
  { path: "/safety", label: "Prioritization (MSP)" },
  { path: "/recommendations", label: "Recommendations" },
  { path: "/report", label: "Report" },
] as const;

export function RunNav({ projectId, runId, runMode }: Props) {
  const base = `/projects/${projectId}/runs/${runId}`;
  return (
    <nav
      className="flex flex-wrap items-center gap-2 border-b border-zinc-800 pb-3 text-sm"
      aria-label="Run sections"
    >
      {runMode ? (
        <span
          className={
            runMode === "FICTIONAL_DEMO"
              ? "rounded border border-amber-700 px-2 py-1 text-amber-200"
              : runMode === "REAL_ANALYSIS"
                ? "rounded border border-teal-700 px-2 py-1 text-teal-200"
                : "rounded border border-zinc-600 px-2 py-1 text-zinc-300"
          }
          data-testid="run-mode-badge"
        >
          {runMode}
        </span>
      ) : null}
      {SECTIONS.map((section) => (
        <Link
          key={section.path || "summary"}
          href={`${base}${section.path}`}
          className="rounded border border-zinc-700 px-2 py-1 hover:border-teal-600 focus:outline focus:outline-2 focus:outline-teal-500"
        >
          {section.label}
        </Link>
      ))}
    </nav>
  );
}
