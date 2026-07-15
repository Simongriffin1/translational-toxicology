"use client";

import { DEFAULT_DEV_AUTH, getApiBase } from "@/lib/dev-auth";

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
  async function onClick(): Promise<void> {
    const apiBase = getApiBase();
    const auth = DEFAULT_DEV_AUTH;
    const response = await fetch(
      `${apiBase}/projects/${projectId}/runs/${runId}/tables/${tableName}`,
      {
        headers: {
          Authorization: `Bearer dev:${auth.email}`,
          "X-Organization-Id": auth.organizationId,
        },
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
