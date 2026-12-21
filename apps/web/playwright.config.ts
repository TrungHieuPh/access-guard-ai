import { tmpdir } from "node:os";
import { join } from "node:path";

import { defineConfig, devices } from "@playwright/test";

// E2E runs the real stack: apps/api (in-memory store, fresh per run) + a production build of apps/web.
// Dedicated ports so a local `npm run dev` / uvicorn on 3000/8000 keeps working.
const API_PORT = 8100;
const WEB_PORT = 3100;
const API_URL = `http://localhost:${API_PORT}`;
const WEB_URL = `http://localhost:${WEB_PORT}`;
// Approved access rules are saved to disk: a new folder per run, so every run starts from the YAML.
const POLICY_STORE_DIR = join(tmpdir(), `itops19-e2e-${Date.now()}`);
const API_PYTHON = process.platform === "win32" ? ".venv\\Scripts\\python.exe" : ".venv/bin/python";

export default defineConfig({
  testDir: "./e2e",
  // Specs share one backend whose state they mutate, so run them in order on one worker without retries.
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: WEB_URL,
    trace: "retain-on-failure",
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: [
    {
      command: `${API_PYTHON} -m uvicorn app.main:app --port ${API_PORT}`,
      cwd: "../api",
      url: `${API_URL}/docs`,
      reuseExistingServer: false,
      timeout: 60_000,
      // Empty key: the template explainer answers, so AI text is deterministic and no network is needed.
      env: { OPENAI_API_KEY: "", CORS_ORIGINS: JSON.stringify([WEB_URL]), POLICY_STORE_DIR },
    },
    {
      command: `npm run build && npx next start --port ${WEB_PORT}`,
      url: WEB_URL,
      reuseExistingServer: false,
      timeout: 300_000,
      env: { NEXT_PUBLIC_API_URL: API_URL, NEXT_PUBLIC_USE_MOCK: "false" },
    },
  ],
});
