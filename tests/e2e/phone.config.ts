import { defineConfig, devices } from '@playwright/test';

/** The phone edition: build it first with `npm run build:phone` in the folder frontend. No Python is involved. */
const url = 'http://127.0.0.1:8798/app/';
const { defaultBrowserType: _, ...iphone } = devices['iPhone 15'];
export default defineConfig({
  testDir: 'phone',
  outputDir: '.results-phone',
  timeout: 40_000,
  expect: { timeout: 12_000 },
  workers: 4,
  fullyParallel: true,
  reporter: [['list']],
  use: { ...iphone, browserName: process.env.WEBKIT ? 'webkit' : 'chromium', baseURL: url, trace: 'off', screenshot: 'only-on-failure' },
  webServer: { command: 'node phone-server.mjs', url, timeout: 20_000, reuseExistingServer: false, env: { PORT: '8798' } },
});
