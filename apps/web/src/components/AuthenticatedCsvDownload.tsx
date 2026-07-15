"use client";

import { getApiBase } from "@/lib/dev-auth";
import { useAppAuth } from "@/components/AuthProvider";

type Props = {
  projectId: string;
  runId: string;
  tableName: string;
  label?: string;
};

export function AuthenticatedCsvDownload({
  projectId,
  runId,
  tableName,
  label,
}: Props) {
  const auth = useAppAuth();

  async function onClick(): Promise<void> {
    const apiBase = getApiBase();
    const headers: Record<string, string> = {
      "X-Organization-Id": auth.organizationId,
    };
    if (auth.mode === "development") {
      headers.Authorization = `Bearer dev:${auth.email}`;
    } else if (auth.csrfToken) {
      headers["X-CSRF-Token"] = auth.csrfToken;
    }
    const response = await fetch(
      `${apiBase}/projects/${projectId}/runs/${runId}/tables/${tableName}`,
      {
        credentials: auth.mode === "oidc" ? "include" : undefined,
        headers,
      },
    );
    if (!response.ok) {
      throw new Error(`Download failed: HTTP ${response.status}`);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${runId}_${tableName}.csv`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <button
      type="button"
      className="text-sm text-teal-300 hover:underline"
      onClick={() => {
        void onClick().catch((error: unknown) => {
          window.alert(
            error instanceof Error ? error.message : "CSV download failed",
          );
        });
      }}
      data-testid={`csv-download-${tableName}`}
    >
      {label ?? `Download CSV: ${tableName}`}
    </button>
  );
}
