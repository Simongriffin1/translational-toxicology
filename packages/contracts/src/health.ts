import { z } from "zod";

export const liveResponseSchema = z.object({
  status: z.literal("ok"),
});

export const readyResponseSchema = z.object({
  status: z.enum(["ok", "unavailable"]),
  database: z.enum(["up", "down"]),
});

export const versionResponseSchema = z.object({
  name: z.string().min(1),
  version: z.string().min(1),
  git_sha: z.string().min(1),
  app_env: z.enum(["development", "test", "staging", "production"]),
});

export type LiveResponse = z.infer<typeof liveResponseSchema>;
export type ReadyResponse = z.infer<typeof readyResponseSchema>;
export type VersionResponse = z.infer<typeof versionResponseSchema>;
