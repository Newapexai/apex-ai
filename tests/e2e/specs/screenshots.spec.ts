// npm run screenshots  writes the pictures in ../../screenshots. They come from the running app in simulated
// mode, so the banner that calls the data synthetic is part of every picture.
import { devices, type Browser } from '@playwright/test';
import { mkdirSync } from 'node:fs';
import { expect, open, test } from './base';

const OUT = '../../screenshots';
mkdirSync(OUT, { recursive: true });
test.describe.configure({ mode: 'serial' });

const DESKTOP = { viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 2 };
const { defaultBrowserType: _, ...PHONE } = devices['iPhone 15'];

async function shoot(browser: Browser, options: object, name: string, path: string, before?: (page: import('@playwright/test').Page) => Promise<void>) {
  const context = await browser.newContext({ ...options, serviceWorkers: 'block' });
  const page = await context.newPage();
  const problems: string[] = [];
  page.on('pageerror', (e) => problems.push(e.message));
  await open(page, path);
  await before?.(page);
  await page.mouse.move(0, 0);
  await page.waitForTimeout(700);
  await page.screenshot({ path: `${OUT}/${name}.png` });
  await context.close();
  expect(problems).toEqual([]);
}

const ask = (q: string) => async (page: import('@playwright/test').Page) => {
  await page.getByRole('button', { name: q }).click();
  await expect(page.locator('article mark')).toBeVisible();
};

test('desktop with the analyst beside the page', async ({ browser, request }) => {
  await request.put('/api/settings/ui', { data: { analyst_open: true } });
  await shoot(browser, DESKTOP, 'desktop-dashboard', '/');
  await shoot(browser, DESKTOP, 'crypto-terminal', '/asset/crypto:bitcoin', ask('How risky is BTC?'));
  await shoot(browser, DESKTOP, 'ai-analyst', '/analyst', ask('Why did Bitcoin move today?'));
});

test('desktop pages', async ({ browser, request }) => {
  await request.put('/api/settings/ui', { data: { analyst_open: false } });
  await shoot(browser, DESKTOP, 'crypto-market', '/crypto');
  await shoot(browser, DESKTOP, 'stock-market', '/stocks');
  await shoot(browser, DESKTOP, 'stock-terminal', '/asset/stock:NVDA');
  await shoot(browser, DESKTOP, 'meme-coin-scanner', '/memes', async (page) => {
    await page.getByRole('button', { name: /Extreme 100/ }).first().click();
  });
  await shoot(browser, DESKTOP, 'market-scanner', '/scanner');
  await shoot(browser, DESKTOP, 'news', '/news');
  await shoot(browser, DESKTOP, 'paper-trading', '/paper');
  await shoot(browser, DESKTOP, 'backtesting', '/backtest');
  await shoot(browser, DESKTOP, 'forecast-lab', '/lab');
  await shoot(browser, DESKTOP, 'watchlists-alerts', '/watchlists');
  await shoot(browser, DESKTOP, 'settings', '/settings');
  await request.put('/api/settings/ui', { data: { analyst_open: true } });
});

test('iPhone', async ({ browser }) => {
  await shoot(browser, PHONE, 'mobile-dashboard', '/');
  await shoot(browser, PHONE, 'mobile-crypto', '/crypto');
  await shoot(browser, PHONE, 'mobile-chart', '/asset/crypto:bitcoin');
  await shoot(browser, PHONE, 'mobile-scanner', '/scanner');
  await shoot(browser, PHONE, 'mobile-watchlist', '/watchlists');
  await shoot(browser, PHONE, 'mobile-paper-trading', '/paper');
  await shoot(browser, PHONE, 'mobile-analyst', '/analyst', ask('What is going on in the market?'));
  await shoot(browser, PHONE, 'mobile-menu', '/', async (page) => {
    await page.getByRole('button', { name: /More/ }).click();
  });
});
