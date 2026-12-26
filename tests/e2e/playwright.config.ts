import { defineConfig, devices } from '@playwright/test';

const PORT = 8799;
const url = `http://127.0.0.1:${PORT}`;
// The iPhone project uses the size, touch and user agent of an iPhone. The browser engine is Chromium unless
// WEBKIT=1 is set, because WebKit has to be downloaded first (npx playwright install webkit).
const { defaultBrowserType: _, ...iphone } = devices['iPhone 15'];

export default defineConfig({
  testDir: 'specs',
  outputDir: '.results',
  timeout: 40_000,
  expect: { timeout: 12_000 },
  workers: 4,
  fullyParallel: false,
  reporter: [['list']],
  use: { baseURL: url, trace: 'off', screenshot: 'only-on-failure', serviceWorkers: 'block' },
  webServer: { command: 'node server.mjs', url: `${url}/api/health`, timeout: 120_000, reuseExistingServer: false, env: { PORT: String(PORT) } },
  projects: [
    { name: 'desktop', testIgnore: /iphone|screenshots/, use: { browserName: 'chromium', viewport: { width: 1440, height: 900 } } },
    { name: 'iphone', testMatch: /iphone|pages/, use: { ...iphone, browserName: process.env.WEBKIT ? 'webkit' : 'chromium' } },
    { name: 'screenshots', testMatch: /screenshots/, timeout: 90_000, use: { browserName: 'chromium' } },
  ],
});
