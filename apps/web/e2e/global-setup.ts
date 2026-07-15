import { execSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

export default async function globalSetup(): Promise<void> {
  const repoRoot = path.resolve(__dirname, "../../..");
  const dbPath = path.join(repoRoot, ".data", "playwright-api.db");
  fs.mkdirSync(path.dirname(dbPath), { recursive: true });
  if (fs.existsSync(dbPath)) {
    fs.unlinkSync(dbPath);
  }
  const databaseUrl = `sqlite+pysqlite:///${dbPath}`;
  const env = {
    ...process.env,
    PATH: `${process.env.HOME}/.local/bin:${process.env.PATH ?? ""}`,
    DATABASE_URL: databaseUrl,
    APP_ENV: "development",
    DEV_AUTH_ENABLED: "true",
    DEV_AUTH_DEFAULT_USER_EMAIL: "scientist@example.com",
    WEB_ORIGIN: "http://127.0.0.1:3000",
    LOG_LEVEL: "WARNING",
  };
  execSync("uv run alembic upgrade head", {
    cwd: path.join(repoRoot, "services/api"),
    env,
    stdio: "inherit",
  });
  execSync("uv run python -m hss_api.cli_seed", {
    cwd: path.join(repoRoot, "services/api"),
    env,
    stdio: "inherit",
  });
  process.env.PLAYWRIGHT_DATABASE_URL = databaseUrl;
}
