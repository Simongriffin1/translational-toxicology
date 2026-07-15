import type { ReactNode } from "react";

type Props = {
  kind: "loading" | "empty" | "error" | "ok";
  emptyMessage?: string;
  errorMessage?: string;
  children?: ReactNode;
};

export function StatusPanel({
  kind,
  emptyMessage,
  errorMessage,
  children,
}: Props) {
  if (kind === "loading") {
    return (
      <p className="text-zinc-400" data-testid="status-loading">
        Loading…
      </p>
    );
  }
  if (kind === "empty") {
    return (
      <p className="text-zinc-400" data-testid="status-empty">
        {emptyMessage ?? "Nothing here yet."}
      </p>
    );
  }
  if (kind === "error") {
    return (
      <div className="space-y-1" data-testid="status-error">
        <p className="text-red-300">Something went wrong</p>
        <p className="text-sm text-zinc-500">{errorMessage}</p>
      </div>
    );
  }
  return <>{children}</>;
}
