import type { AppAuth, DevAuth } from "./api";

/** Development-only defaults aligned with `make seed`. */
export const DEFAULT_DEV_AUTH: DevAuth = {
  email: "scientist@example.com",
  organizationId: "11111111-1111-4111-8111-111111111111",
};

export function asDevelopmentAuth(auth: DevAuth = DEFAULT_DEV_AUTH): AppAuth {
  return {
    mode: "development",
    email: auth.email,
    organizationId: auth.organizationId,
  };
}

export function getApiBase(): string {
  return (
    process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
  ).replace(/\/$/, "");
}
