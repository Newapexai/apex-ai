import { expect, open, test } from './base';

test('the bottom bar and the More sheet reach every page', async ({ page }) => {
  await open(page, '/');
  const bar = page.getByRole('navigation', { name: 'Main' });
  for (const [tab, heading] of [['Markets', 'Crypto'], ['Scanner', 'Scanner'], ['Paper', 'Paper trading'], ['Home', 'Dashboard']] as const) {
    await bar.getByRole('link', { name: tab }).tap();
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible();
  }
  for (const [item, heading] of [['Watchlists', 'Watchlists and alerts'], ['Forecast lab', 'Forecast lab'], ['Settings', 'Settings']] as const) {
    await bar.getByRole('button', { name: /More/ }).tap();
    await page.getByRole('dialog').getByRole('link', { name: item }).tap();
    await expect(page.getByRole('heading', { level: 1, name: heading })).toBeVisible();
    await expect(page.getByRole('dialog')).toHaveCount(0);
  }
});

test('buttons are large enough for a finger and fields do not make iOS zoom', async ({ page }) => {
  for (const path of ['/', '/crypto', '/paper', '/settings', '/watchlists']) {
    await open(page, path);
    const small = await page.evaluate(() =>
      [...document.querySelectorAll<HTMLElement>('button, select, input')]
        .filter((e) => e.checkVisibility() && !e.closest('.sr-only'))
        .map((e) => ({ e, r: e.getBoundingClientRect() }))
        .filter(({ e, r }) => r.width > 0 && (r.height < 24 || (/INPUT|SELECT/.test(e.tagName) && parseFloat(getComputedStyle(e).fontSize) < 16)))
        .map(({ e, r }) => `${e.tagName} ${e.getAttribute('aria-label') ?? e.textContent} ${Math.round(r.width)}x${Math.round(r.height)}`),
    );
    expect(small, path).toEqual([]);
  }
});

test('trading works with touch', async ({ page }) => {
  await open(page, '/asset/crypto:cardano');
  await page.getByRole('button', { name: 'Paper trade' }).tap();
  const sheet = page.getByRole('dialog');
  await sheet.getByLabel('Amount in USD').fill('250');
  await expect(sheet).toContainText('Total cost');
  await sheet.getByRole('button', { name: /Buy ADA/ }).tap();
  await expect(sheet).toHaveCount(0);
  await expect(page.getByText('Your paper position')).toBeVisible();
});

test('the analyst answers on the phone', async ({ page }) => {
  await open(page, '/analyst');
  await page.getByRole('button', { name: 'What is going on in the market?' }).tap();
  await expect(page.locator('article').last()).toContainText('Facts');
});
