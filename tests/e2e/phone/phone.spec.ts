import AxeBuilder from '@axe-core/playwright';
import { expect, test as base, type Page } from '@playwright/test';

/** A page that may not contact anybody still has to work, with saved data that is marked as saved. */
const test = base.extend<{ watch: void }>({
  watch: [
    async ({ page }, use) => {
      const problems: string[] = [];
      page.on('pageerror', (e) => problems.push(`script: ${e.message}`));
      page.on('console', (m) => m.type() === 'error' && !/Content Security Policy|Refused to connect/.test(m.text()) && problems.push(`console: ${m.text()}`));
      page.on('response', (r) => r.status() >= 400 && problems.push(`${r.status()} ${r.url()}`));
      await use();
      expect(problems).toEqual([]);
    },
    { auto: true },
  ],
});
async function open(page: Page, name: string) {
  await page.goto(`#${name}`);
  await expect(page.locator('h1').first()).toBeVisible();
  await expect(page.locator('.skeleton')).toHaveCount(0);
}
const go = (page: Page, name: string) => page.evaluate((n) => void (location.hash = n), name);
const PAGES: [string, string][] = [
  ['home', 'Dashboard'], ['crypto', 'Crypto'], ['stocks', 'Stocks'], ['memes', 'Meme coins'], ['scanner', 'Scanner'], ['news', 'News'], ['analyst', 'Analyst'], ['paper', 'Paper trading'], ['backtest', 'Backtesting'],
  ['lab', 'Forecast lab'], ['watchlists', 'Watchlists and alerts'], ['options', 'Settings'], ['asset-crypto-bitcoin', 'Bitcoin BTC'], ['asset-stock-AAPL', 'Apple AAPL'], ['asset-stock-BRK-B', 'Berkshire Hathaway B BRK.B'], ['asset-index-GSPC', 'S&P 500 GSPC'], ['asset-etf-SPY', 'SPY'],
];
for (const [name, title] of PAGES)
  test(`page ${name}`, async ({ page }) => {
    await open(page, name);
    await expect(page.locator('h1').first()).toContainText(title);
    await expect(page.getByText('Not live.', { exact: true })).toBeVisible();
    expect(await page.evaluate(() => document.querySelector('#main')!.scrollWidth - document.querySelector('#main')!.clientWidth)).toBeLessThanOrEqual(0);
    const { violations } = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze();
    expect(violations.map((v) => `${v.id}: ${v.nodes[0]!.html.slice(0, 160)}`)).toEqual([]);
    // Nothing may speak of a computer that this edition does not have.
    expect(await page.locator('#main').innerText()).not.toMatch(/\bPC\b|\bserver\b|\.env|Ollama|local model/i);
  });

test('buys, sells and keeps the account after a reload', async ({ page }) => {
  await open(page, 'asset-crypto-bitcoin');
  await page.getByRole('button', { name: 'Paper trade' }).click();
  const ticket = page.getByRole('dialog');
  await ticket.getByLabel(/amount/i).first().fill('5000');
  await expect(ticket.getByText(/fee/i).first()).toBeVisible();
  await ticket.getByRole('button', { name: /^buy/i }).last().click();
  await expect(ticket).toHaveCount(0);
  await go(page, 'paper');
  await expect(page.locator('main').getByText('BTC').first()).toBeVisible();
  await page.reload();
  await expect(page.locator('main').getByText('BTC').first()).toBeVisible();
  const cash = await page.evaluate(() => JSON.parse(localStorage.getItem('apex-phone:paper')!).cash as string);
  expect(Number(cash)).toBeGreaterThan(94_999);
  expect(Number(cash)).toBeLessThan(95_000.01);
  await page.locator('main').getByRole('button', { name: 'Sell' }).first().click();
  await page.getByRole('dialog').getByRole('button', { name: /^(all|100 ?%|max)/i }).first().click();
  await page.getByRole('dialog').getByRole('button', { name: /^sell/i }).last().click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await expect.poll(() => page.evaluate(() => JSON.parse(localStorage.getItem('apex-phone:paper')!).fills.length as number)).toBe(2);
});

test('scans the market by itself', async ({ page }) => {
  await open(page, 'scanner');
  await expect(page.getByText(/^\s*1\d\d assets/).first()).toBeVisible({ timeout: 30_000 });
  // A few large coins trade nowhere with a public price history. The page says how many.
  const [, scanned, missing] = /(\d+) assets.*?(?:, (\d+) without data)?$/.exec(await page.locator('main h2').first().innerText())!;
  expect(Number(scanned)).toBeGreaterThan(140);
  expect(Number(missing ?? 0)).toBeLessThan(15);
});

for (const [question, answer] of [
  ['What is going on in the market?', 'Market overview'], ['Why did Bitcoin move today?', 'Bitcoin was at'], ['Compare Nvidia and Bitcoin', 'NVDA'], ['What if Ethereum drops 30%?', 'Hypothetical: Ethereum'], ['How risky is Solana?', 'Risk profile of Solana'],
  ['What does RSI mean?', 'Relative Strength Index'], ['Any news about Bitcoin?', 'stor'], ['How is my paper portfolio doing?', 'paper account'], ['How did Apple perform over the last year?', 'Past performance of Apple'],
] as const)
  test(`analyst: ${question}`, async ({ page }) => {
    await open(page, 'analyst');
    await page.getByPlaceholder('Ask the analyst').fill(question);
    await page.getByRole('button', { name: 'Ask', exact: true }).click();
    await expect(page.locator('article h3').first()).toContainText(answer);
    await expect(page.locator('article').getByText(/NaN|undefined|null/)).toHaveCount(0);
  });

test('runs a backtest', async ({ page }) => {
  await open(page, 'backtest');
  await page.getByRole('button', { name: /run/i }).first().click();
  await expect(page.getByText(/trades/i).first()).toBeVisible();
  await expect(page.getByText(/survivorship/).first()).toBeVisible();
  await expect(page.getByText(/uses saved history that ends on/).first()).toBeVisible();
});

test('a forecast without live prices is refused with the reason', async ({ page }) => {
  await open(page, 'lab');
  await page.getByRole('button', { name: 'Record forecast' }).click();
  await expect(page.getByText(/needs a live price/)).toBeVisible();
});

test('watchlist, alert, search and back button', async ({ page }) => {
  await open(page, 'home');
  await page.getByRole('button', { name: 'Search' }).click();
  await page.getByRole('dialog').getByRole('combobox').or(page.getByRole('dialog').getByRole('textbox')).first().fill('nvidia');
  await page.getByRole('dialog').getByText('NVDA').first().click();
  await expect(page.locator('h1')).toContainText('NVIDIA');
  await page.getByRole('button', { name: /favou?rites/i }).first().click();
  await page.getByRole('button', { name: 'Alert', exact: true }).click();
  await page.getByRole('dialog').getByRole('textbox').first().fill('1');
  await page.getByRole('dialog').getByRole('button', { name: /create|save|add/i }).last().click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await go(page, 'watchlists');
  await expect(page.locator('main').getByText('NVDA').first()).toBeVisible();
  await page.getByRole('button', { name: 'Back' }).click();
  await expect(page.locator('h1')).toContainText('NVIDIA');
});

test('backup, erase and restore', async ({ page }) => {
  await open(page, 'asset-stock-AAPL');
  await page.getByRole('button', { name: /favou?rites/i }).first().click();
  await go(page, 'options');
  await page.getByRole('button', { name: 'Copy a backup' }).click();
  const box = page.getByLabel('Backup text');
  await expect(box).toHaveValue(/AAPL/);
  const text = await box.inputValue();
  await page.getByRole('button', { name: 'Erase everything' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Erase' }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem('apex-phone:watchlists'))).toBeNull();
  await expect(page.getByText('Everything is erased')).toBeVisible();
  await expect(box).toHaveValue(text); // it may be the only backup
  await box.fill('nonsense');
  await page.getByRole('button', { name: 'Restore' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Restore' }).click();
  await expect(page.getByText('This is not a complete backup text')).toBeVisible();
  await box.fill(text);
  await page.getByRole('button', { name: 'Restore' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Restore' }).click();
  await expect.poll(() => page.evaluate(() => localStorage.getItem('apex-phone:watchlists') ?? '')).toContain('AAPL');
});

test('the second copy brings the account back after the phone deleted its data', async ({ page }) => {
  // Stands in for the private storage of the page host. sessionStorage plays the part of the account on the other side.
  await page.addInitScript(() => {
    const KEY = 'fake-host';
    const all = () => JSON.parse(sessionStorage.getItem(KEY) ?? '{}');
    let tell = (_: unknown) => {};
    const shot = () => ({ metadata: { fromCache: false }, docs: Object.entries(all()).map(([id, d]) => ({ id, data: () => d })) });
    const home = {
      doc: (id: string) => ({ set: async (d: unknown) => (sessionStorage.setItem(KEY, JSON.stringify({ ...all(), [id]: d })), tell(shot())) }),
      onSnapshot: (next: (_: unknown) => void) => ((tell = next), setTimeout(() => next(shot()), 300), () => {}),
    };
    Object.assign(window, { claude: { use: async (n: string) => (n === 'user' ? { id: async () => 'u1' } : { collection: () => home }) } });
  });
  await open(page, 'asset-stock-AAPL');
  await page.getByRole('button', { name: /favou?rites/i }).first().click();
  await expect.poll(() => page.evaluate(() => sessionStorage.getItem('fake-host') ?? ''), { timeout: 8000 }).toContain('AAPL');
  await page.evaluate(() => localStorage.clear());
  await page.goto('about:blank');
  await open(page, 'watchlists');
  await expect(page.locator('main').getByText('AAPL').first()).toBeVisible();
  await go(page, 'options');
  await expect(page.getByText(/A second, private copy is kept/)).toBeVisible();
});

test('works when the browser refuses to store anything', async ({ page }) => {
  await page.addInitScript(() => Object.defineProperty(window, 'localStorage', { get: () => { throw new DOMException('no', 'SecurityError'); } }));
  await open(page, 'options');
  await expect(page.getByText(/does not let the app store anything/)).toBeVisible();
});
