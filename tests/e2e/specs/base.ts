import { expect, test as base, type Page } from '@playwright/test';

/** Every test fails on a script error, a console error or an unexpected server error. */
export const test = base.extend<{ problems: string[]; watch: void }>({
  problems: async ({}, use) => use([]),
  watch: [
    async ({ page, problems }, use) => {
      page.on('pageerror', (e) => problems.push(`script: ${e.message}`));
      page.on('console', (m) => m.type() === 'error' && !m.text().startsWith('Failed to load resource') && problems.push(`console: ${m.text()}`));
      // Coin details come from one source with a strict limit. The page has to live without them.
      page.on('response', (r) => r.status() >= 400 && !/crypto\/[^/]+\/detail/.test(r.url()) && problems.push(`${r.status()} ${r.request().method()} ${r.url()}`));
      await use();
      expect(problems).toEqual([]);
    },
    { auto: true },
  ],
});
export { expect };

export async function loaded(page: Page) {
  await expect(page.locator('main')).toBeVisible();
  await expect(page.locator('.skeleton')).toHaveCount(0, { timeout: 25_000 });
}
export async function open(page: Page, path: string) {
  await page.goto(path);
  await loaded(page);
}
export const PAGES = {
  dashboard: ['/', 'Dashboard'],
  crypto: ['/crypto', 'Crypto'],
  stocks: ['/stocks', 'Stocks'],
  coin: ['/asset/crypto:bitcoin', 'Bitcoin BTC'],
  stock: ['/asset/stock:NVDA', 'NVIDIA NVDA'],
  index: ['/asset/index:^GSPC', 'S&P 500 GSPC'],
  memes: ['/memes', 'Meme coins'],
  scanner: ['/scanner', 'Scanner'],
  news: ['/news', 'News'],
  analyst: ['/analyst', 'Analyst'],
  paper: ['/paper', 'Paper trading'],
  backtest: ['/backtest', 'Backtesting'],
  lab: ['/lab', 'Forecast lab'],
  watchlists: ['/watchlists', 'Watchlists and alerts'],
  settings: ['/settings', 'Settings'],
} as const;
