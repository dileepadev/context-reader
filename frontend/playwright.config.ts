import { existsSync, rmSync } from "node:fs";

import { defineConfig, devices } from "@playwright/test";

const WEB = "http://localhost:3010";
const API = "http://localhost:8010";
const DATA = `${__dirname}/.e2e`;

// This file is also loaded by every worker. Only the first time starts with an empty store.
if (!process.env.TEST_WORKER_INDEX) rmSync(DATA, { recursive: true, force: true });

export default defineConfig({
  testDir: "e2e",
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["github"]] : "list",
  use: { baseURL: WEB, trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: devices["Desktop Chrome"] },
    { name: "phone", use: devices["Pixel 7"] },
  ],
  webServer: [
    {
      command: `${existsSync("../backend/.venv/bin/python") ? ".venv/bin/python" : "python"} -m uvicorn main:app --port 8010`,
      cwd: "../backend",
      env: {
        AI_PROVIDER: "demo",
        CHROMA_PERSIST_DIR: `${DATA}/chroma`,
        LOG_DIR: `${DATA}/logs`,
        CORS_ORIGINS: WEB,
      },
      url: `${API}/health`,
      timeout: 60_000,
    },
    {
      command: "npm run build && npm run start -- --port 3010",
      env: { NEXT_PUBLIC_API_URL: API },
      url: WEB,
      timeout: 120_000,
    },
  ],
});
