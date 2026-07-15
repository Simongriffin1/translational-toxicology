"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import {
  liveResponseSchema,
  readyResponseSchema,
  versionResponseSchema,
  type LiveResponse,
  type ReadyResponse,
  type VersionResponse,
} from "@hss/contracts";
import { parsePublicEnv } from "@hss/config";
import { uiPackageLabel } from "@hss/ui";

type ApiState =
  | { kind: "loading" }
  | {
      kind: "ok";
      live: LiveResponse;
      ready: ReadyResponse;
      version: VersionResponse;
    }
  | { kind: "error"; message: string };

export default function Home() {
  const env = parsePublicEnv({
    APP_ENV: process.env.NEXT_PUBLIC_APP_ENV,
    NEXT_PUBLIC_API_BASE_URL: process.env.NEXT_PUBLIC_API_BASE_URL,
    NEXT_PUBLIC_APP_VERSION: process.env.NEXT_PUBLIC_APP_VERSION,
  });
  const [apiState, setApiState] = useState<ApiState>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;

    async function probe(): Promise<void> {
      try {
        const base = env.NEXT_PUBLIC_API_BASE_URL.replace(/\/$/, "");
        const [liveRes, readyRes, versionRes] = await Promise.all([
          fetch(`${base}/health/live`),
          fetch(`${base}/health/ready`),
          fetch(`${base}/version`),
        ]);
        if (!liveRes.ok || !readyRes.ok || !versionRes.ok) {
          throw new Error(
            `API returned non-OK status (live=${liveRes.status}, ready=${readyRes.status}, version=${versionRes.status})`,
          );
        }
        const live = liveResponseSchema.parse(await liveRes.json());
        const ready = readyResponseSchema.parse(await readyRes.json());
        const version = versionResponseSchema.parse(await versionRes.json());
        if (!cancelled) {
          setApiState({ kind: "ok", live, ready, version });
        }
      } catch (error) {
        if (!cancelled) {
          const message =
            error instanceof Error
              ? error.message
              : "Unknown API probe failure";
          setApiState({ kind: "error", message });
        }
      }
    }

    void probe();
    return () => {
      cancelled = true;
    };
  }, [env.NEXT_PUBLIC_API_BASE_URL]);

  return (
    <main className="min-h-screen bg-zinc-950 text-zinc-50 px-6 py-16">
      <div className="mx-auto max-w-2xl space-y-8">
        <header className="space-y-3">
          <p className="text-sm uppercase tracking-[0.2em] text-teal-300/80">
            Research use only
          </p>
          <h1 className="text-4xl font-semibold tracking-tight">
            Human Safety Simulator
          </h1>
          <p className="text-zinc-400 leading-relaxed">
            Decision-support for translational toxicology. Does not determine
            clinical safety.
          </p>
        </header>

        <p className="text-sm">
          <Link
            href="/projects"
            className="text-teal-300 underline-offset-2 hover:underline"
          >
            Open projects (candidates &amp; experiments)
          </Link>
        </p>

        <section
          className="space-y-3 border border-zinc-800 rounded-lg p-5"
          aria-live="polite"
        >
          <h2 className="text-lg font-medium">API reachability</h2>
          {apiState.kind === "loading" && (
            <p className="text-zinc-400">Checking API…</p>
          )}
          {apiState.kind === "error" && (
            <div className="space-y-1">
              <p className="text-red-300">API unreachable</p>
              <p className="text-sm text-zinc-500">{apiState.message}</p>
              <p className="text-sm text-zinc-500">
                Base URL: {env.NEXT_PUBLIC_API_BASE_URL}. Start the API with
                `make api`.
              </p>
            </div>
          )}
          {apiState.kind === "ok" && (
            <dl className="grid grid-cols-[8rem_1fr] gap-2 text-sm">
              <dt className="text-zinc-500">Live</dt>
              <dd>{apiState.live.status}</dd>
              <dt className="text-zinc-500">Ready</dt>
              <dd>
                {apiState.ready.status} (database {apiState.ready.database})
              </dd>
              <dt className="text-zinc-500">Version</dt>
              <dd>
                {apiState.version.name} {apiState.version.version} (
                {apiState.version.git_sha})
              </dd>
              <dt className="text-zinc-500">App env</dt>
              <dd>{apiState.version.app_env}</dd>
            </dl>
          )}
        </section>

        <p className="text-xs text-zinc-600">{uiPackageLabel()}</p>
      </div>
    </main>
  );
}
