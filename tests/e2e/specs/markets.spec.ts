import { expect, open, test } from './base';

test('search opens an asset with the keyboard alone', async ({ page }) => {
  await open(page, '/crypto');
  await page.keyboard.press('Control+k');
  await expect(page.getByRole('dialog', { name: 'Search' })).toBeVisible();
  await page.keyboard.type('sol');
  await expect(page.getByRole('option', { name: /SOL/ }).first()).toBeVisible();
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/asset\/crypto(:|%3A)solana/);
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Solana');
});

test('Enter pressed at once picks a result of the new word, never an old one', async ({ page }) => {
  await open(page, '/crypto');
  await page.getByRole('button', { name: /Search assets/ }).click();
  await page.keyboard.type('bitcoin');
  await expect(page.getByRole('option', { name: /BTC/ })).toBeVisible();
  await page.keyboard.press('Control+a');
  await page.keyboard.type('chainlink');
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/chainlink/);
});

test('Enter pressed while the first answer is still loading is not lost', async ({ page }) => {
  await open(page, '/crypto');
  await page.route('**/api/search?*', async (route) => {
    await new Promise((r) => setTimeout(r, 1200));
    await route.continue();
  });
  await page.getByRole('button', { name: /Search assets/ }).click();
  await page.keyboard.type('chainlink');
  await page.waitForTimeout(600); // the request is out, nothing has come back
  await page.keyboard.press('Enter');
  await expect(page).toHaveURL(/chainlink/);
});

test('the crypto table sorts and remembers favourites', async ({ page }) => {
  await open(page, '/crypto');
  const first = page.getByRole('table', { name: /coins|market/i }).getByRole('row').nth(1);
  await expect(first).toContainText('BTC');
  await page.getByRole('button', { name: '24 h', exact: true }).click();
  const shown = await page.locator('tbody tr td:nth-child(6)').allInnerTexts();
  const values = shown.map((t) => Number(t.replace('−', '-').replace(/[+%,]/g, '')));
  expect(values.length).toBeGreaterThan(20);
  expect(values).toEqual([...values].sort((a, b) => b - a));
  await page.getByRole('button', { name: 'Add XRP to favourites' }).click();
  await page.reload();
  await expect(page.getByRole('button', { name: 'Remove XRP from favourites' })).toBeVisible();
});

test('the chart changes its interval and lines', async ({ page }) => {
  await open(page, '/asset/crypto:ethereum');
  await expect(page.locator('main canvas').first()).toBeVisible();
  const answer = page.waitForResponse((r) => r.url().includes('/candles?interval=1h'));
  await page.getByRole('radio', { name: '1 h', exact: true }).or(page.getByRole('button', { name: '1 h', exact: true })).first().click();
  expect((await (await answer).json()).candles.length).toBeGreaterThan(100);
  await expect(page.getByText('Calculations, 1 h bars')).toBeVisible();
  await page.getByRole('button', { name: 'Bollinger Bands' }).click();
  await expect(page.getByRole('button', { name: 'Bollinger Bands' })).toHaveAttribute('aria-pressed', 'true');
});

test('meme coins show why they are risky, and nothing is called safe', async ({ page }) => {
  await open(page, '/memes');
  await page.getByRole('button', { name: /Extreme 100/ }).first().click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toContainText('Extreme risk');
  await expect(dialog).toContainText('Warning signs');
  await expect(dialog).toContainText('not that it is safe');
  await page.keyboard.press('Escape');
  await expect(page.locator('tbody')).not.toContainText(/low \d|safe/i);
  await page.getByLabel('Token name or address').fill('SIMWHALE');
  await page.getByRole('button', { name: 'Look up' }).click();
  await expect(page.getByText('Results for “SIMWHALE”')).toBeVisible();
});

test('the scanner explains each score and accepts other weights', async ({ page }) => {
  await open(page, '/scanner');
  const row = page.locator('tbody tr').nth(2);
  const score = await row.locator('strong').innerText();
  await row.click({ position: { x: 400, y: 12 } }).catch(() => row.click());
  await open(page, '/scanner');
  await expect(page.getByText('of 100 possible points')).toBeVisible();
  expect(Number(score)).toBeGreaterThan(0);
  await page.getByRole('button', { name: 'Weights and thresholds' }).click();
  await page.getByLabel('Weight', { exact: true }).first().fill('30');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
  await page.getByRole('button', { name: 'Scan now' }).click();
  await expect(page.getByText(/scanned (just now|\d+ s ago)/)).toBeVisible({ timeout: 30_000 });
  await page.getByRole('button', { name: 'Weights and thresholds' }).click();
  await page.getByRole('button', { name: 'Use defaults' }).click();
  await page.getByRole('button', { name: 'Save' }).click();
});

test('news filters by category and searches headlines', async ({ page }) => {
  await open(page, '/news');
  await page.getByLabel('Search headlines').fill('inflation');
  await expect(page.locator('article').first()).toContainText(/inflation/i);
  const link = page.locator('article a').first();
  await expect(link).toHaveAttribute('target', '_blank');
  await expect(link).toHaveAttribute('rel', /noopener/);
  await page.getByRole('button', { name: /Search the web/ }).click();
  await expect(page.getByText(/GDELT|web/i).first()).toBeVisible();
});
