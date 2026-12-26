import { defineConfig, devices } from "@playwright/test";

/** Runs against a production build and the local Supabase stack. `npm run test:e2e` starts the server itself. */
const port = Number(process.env.PORT ?? 3100);
export default defineConfig({
  testDir: "tests/e2e",
  outputDir: "test-results",
  timeout: 45_000,
  expect: { timeout: 10_000 },
  fullyParallel: true,
  workers: 3,
  reporter: [["list"]],
  use: { actionTimeout: 8_000, navigationTimeout: 15_000, baseURL: process.env.E2E_BASE_URL ?? `http://localhost:${port}`, screenshot: "only-on-failure", locale: "ro-MD" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } }, testIgnore: /mobile\.spec/ },
    { name: "mobile", use: { ...devices["Pixel 7"] }, testMatch: /mobile\.spec/ },
  ],
  webServer: process.env.E2E_BASE_URL ? undefined : { command: `npx next start -p ${port}`, url: `http://localhost:${port}/ro`, timeout: 60_000, reuseExistingServer: false },
});
