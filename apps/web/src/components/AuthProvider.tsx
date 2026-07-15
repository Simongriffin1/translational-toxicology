"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { DEFAULT_DEV_AUTH, getApiBase } from "@/lib/dev-auth";
import type { AppAuth } from "@/lib/api";

type AuthModeResponse = {
  auth_mode: string;
  development_banner: boolean;
  login_path: string | null;
};

type SessionResponse = {
  authenticated: boolean;
  user: { email: string } | null;
  active_organization_id: string | null;
};

export type AuthState =
  | { status: "loading" }
  | { status: "unauthenticated"; loginPath: string | null }
  | { status: "ready"; auth: AppAuth; displayEmail: string };

const CSRF_COOKIE_NAME = "hss_csrf";

function readCsrfCookie(): string | undefined {
  if (typeof document === "undefined") {
    return undefined;
  }
  const prefix = `${CSRF_COOKIE_NAME}=`;
  for (const part of document.cookie.split(";")) {
    const trimmed = part.trim();
    if (trimmed.startsWith(prefix)) {
      return decodeURIComponent(trimmed.slice(prefix.length));
    }
  }
  return undefined;
}

const AuthContext = createContext<AuthState>({ status: "loading" });

export function AuthProvider({ children }: { children: ReactNode }): ReactNode {
  const apiBase = getApiBase();
  const [state, setState] = useState<AuthState>({ status: "loading" });

  const load = useCallback(async (): Promise<void> => {
    try {
      const modeRes = await fetch(`${apiBase}/auth/mode`);
      if (!modeRes.ok) {
        setState({ status: "unauthenticated", loginPath: "/login" });
        return;
      }
      const mode = (await modeRes.json()) as AuthModeResponse;
      if (mode.development_banner || mode.auth_mode === "DEVELOPMENT") {
        setState({
          status: "ready",
          auth: {
            mode: "development",
            email: DEFAULT_DEV_AUTH.email,
            organizationId: DEFAULT_DEV_AUTH.organizationId,
          },
          displayEmail: DEFAULT_DEV_AUTH.email,
        });
        return;
      }
      if (mode.auth_mode !== "OIDC") {
        setState({ status: "unauthenticated", loginPath: null });
        return;
      }
      const sessionRes = await fetch(`${apiBase}/auth/session`, {
        credentials: "include",
      });
      if (!sessionRes.ok) {
        setState({
          status: "unauthenticated",
          loginPath: mode.login_path,
        });
        return;
      }
      const session = (await sessionRes.json()) as SessionResponse;
      if (
        !session.authenticated ||
        !session.active_organization_id ||
        !session.user
      ) {
        setState({
          status: "unauthenticated",
          loginPath: mode.login_path,
        });
        return;
      }
      setState({
        status: "ready",
        auth: {
          mode: "oidc",
          organizationId: session.active_organization_id,
          csrfToken: readCsrfCookie(),
        },
        displayEmail: session.user.email,
      });
    } catch {
      setState({ status: "unauthenticated", loginPath: "/login" });
    }
  }, [apiBase]);

  useEffect(() => {
    void load();
  }, [load]);

  const value = useMemo(() => state, [state]);

  return (
    <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
  );
}

const LOADING_DEV_AUTH = {
  mode: "development" as const,
  email: DEFAULT_DEV_AUTH.email,
  organizationId: DEFAULT_DEV_AUTH.organizationId,
  displayEmail: DEFAULT_DEV_AUTH.email,
};

const UNAUTHENTICATED_FALLBACK = {
  mode: "development" as const,
  email: DEFAULT_DEV_AUTH.email,
  organizationId: DEFAULT_DEV_AUTH.organizationId,
  displayEmail: "not signed in",
};

/** Returns auth for API calls; falls back to development defaults while loading in dev. */
export function useAppAuth():
  | {
      mode: "development";
      email: string;
      organizationId: string;
      displayEmail: string;
    }
  | {
      mode: "oidc";
      organizationId: string;
      csrfToken?: string;
      displayEmail: string;
    } {
  const ctx = useContext(AuthContext);
  return useMemo(() => {
    if (ctx.status === "ready") {
      if (ctx.auth.mode === "development") {
        return {
          mode: "development" as const,
          email: ctx.auth.email,
          organizationId: ctx.auth.organizationId,
          displayEmail: ctx.displayEmail,
        };
      }
      return {
        mode: "oidc" as const,
        organizationId: ctx.auth.organizationId,
        csrfToken: ctx.auth.csrfToken,
        displayEmail: ctx.displayEmail,
      };
    }
    if (ctx.status === "loading") {
      return LOADING_DEV_AUTH;
    }
    return UNAUTHENTICATED_FALLBACK;
  }, [ctx]);
}

export function useAuthState(): AuthState {
  return useContext(AuthContext);
}

/** Stable dependency key for data-loading effects (avoids cancel loops). */
export function useAuthLoadKey(): string {
  const ctx = useContext(AuthContext);
  const auth = useAppAuth();
  if (ctx.status === "loading") {
    return "loading";
  }
  if (auth.mode === "development") {
    return `dev:${auth.email}:${auth.organizationId}`;
  }
  return `oidc:${auth.organizationId}:${auth.csrfToken ?? ""}`;
}
