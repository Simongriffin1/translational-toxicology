import { z } from "zod";

/**
 * Frontend / shared env schema mirroring `.env.example` fields used by the web app.
 * Server secrets (DATABASE_URL) are intentionally omitted from public client validation.
 */
export const publicEnvSchema = z.object({
  APP_ENV: z
    .enum(["development", "test", "staging", "production"])
    .default("development"),
  NEXT_PUBLIC_API_BASE_URL: z.string().url().default("http://localhost:8000"),
  NEXT_PUBLIC_APP_VERSION: z.string().min(1).default("0.1.0"),
});

export type PublicEnv = z.infer<typeof publicEnvSchema>;

export function parsePublicEnv(
  source: Record<string, string | undefined> = process.env,
): PublicEnv {
  const result = publicEnvSchema.safeParse({
    APP_ENV: source.APP_ENV ?? source.NEXT_PUBLIC_APP_ENV,
    NEXT_PUBLIC_API_BASE_URL: source.NEXT_PUBLIC_API_BASE_URL,
    NEXT_PUBLIC_APP_VERSION: source.NEXT_PUBLIC_APP_VERSION,
  });
  if (!result.success) {
    const details = result.error.issues
      .map((i) => `${i.path.join(".")}: ${i.message}`)
      .join("; ");
    throw new Error(`Invalid public environment configuration: ${details}`);
  }
  return result.data;
}
