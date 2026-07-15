"use client";

import { useEffect, useState } from "react";
import { getApiBase } from "@/lib/dev-auth";

type AuthModeResponse = {
  auth_mode: string;
  development_banner: boolean;
  login_path: string | null;
};

export default function LoginPage() {
  const apiBase = getApiBase();
  const [mode, setMode] = useState<AuthModeResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const err = params.get("error");
    if (err) {
      setError("Sign-in failed. Try again or contact your administrator.");
    }
    void fetch(`${apiBase}/auth/mode`)
      .then((r) => r.json())
      .then((data: AuthModeResponse) => setMode(data))
      .catch(() => setError("Unable to reach authentication service."));
  }, [apiBase]);

  const loginHref =
    mode?.login_path != null
      ? `${apiBase}${mode.login_path}?return_to=${encodeURIComponent("/projects")}`
      : null;

  return (
    <main className="mx-auto flex min-h-screen max-w-lg flex-col justify-center gap-6 px-6">
      <h1 className="text-3xl font-semibold tracking-tight text-zinc-100">
        Human Safety Simulator
      </h1>
      <p className="text-sm text-zinc-400">
        Research-use decision support. Sign in to continue. This product does not
        determine clinical safety.
      </p>
      {mode?.development_banner ? (
        <p
          className="rounded border border-amber-600/60 bg-amber-950/40 px-3 py-2 text-sm text-amber-100"
          data-testid="dev-auth-banner"
        >
          DEVELOPMENT authentication is active. Not for production.
        </p>
      ) : null}
      {error ? (
        <p className="text-sm text-red-300" data-testid="login-error">
          {error}
        </p>
      ) : null}
      {loginHref ? (
        <a
          className="inline-flex justify-center rounded bg-zinc-100 px-4 py-2 text-sm font-medium text-zinc-900"
          href={loginHref}
          data-testid="oidc-login"
        >
          Sign in with organization identity
        </a>
      ) : (
        <p className="text-sm text-zinc-400">
          Browser OIDC login is disabled in this environment. Development API
          clients use Bearer <code className="text-zinc-200">dev:&lt;email&gt;</code>{" "}
          headers.
        </p>
      )}
    </main>
  );
}
