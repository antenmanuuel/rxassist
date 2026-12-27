import { defineConfig, devices } from "@playwright/test";

// Other ports than in development, so that both can run at the same time.
const WEB = "http://localhost:3100";
const API = "http://localhost:8100";
const stop = { signal: "SIGTERM", timeout: 10_000 } as const;

/** Tests of the production build in a real browser. Run `pnpm build` first. */
export default defineConfig({
  testDir: "e2e",
  // Not *.test.ts, because Vitest would run those too.
  testMatch: "*.e2e.ts",
  outputDir: "test-results",
  fullyParallel: true,
  forbidOnly: Boolean(process.env.CI),
  reporter: "list",
  use: { baseURL: WEB, trace: "retain-on-failure" },
  projects: [
    { name: "desktop", use: devices["Desktop Chrome"] },
    { name: "phone", use: devices["Pixel 5"] },
  ],
  webServer: [
    {
      name: "API",
      command: "uv run python scripts/serve_browser_tests.py",
      cwd: "..",
      url: `${API}/health`,
      timeout: 120_000,
      gracefulShutdown: stop,
    },
    {
      name: "Web",
      command: "pnpm exec next start -H localhost -p 3100",
      env: { RXASSIST_API_URL: API },
      url: WEB,
      gracefulShutdown: stop,
    },
  ],
});
