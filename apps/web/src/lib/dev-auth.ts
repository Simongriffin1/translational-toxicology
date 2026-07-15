import type { DevAuth } from "./api";

/** Development-only defaults aligned with `make seed`. */
export const DEFAULT_DEV_AUTH: DevAuth = {
  email: "scientist@example.com",
  organizationId: "11111111-1111-4111-8111-111111111111",
};

export function getApiBase(): string {
  return (
    process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
  ).replace(/\/$/, "");
}
