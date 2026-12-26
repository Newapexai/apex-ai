import { expect, open, test } from './base';

test('the analyst keeps facts, calculations, interpretation and unknowns apart', async ({ page }) => {
  await open(page, '/analyst');
  await page.getByLabel('Question').fill('Why did Ethereum move today?');
  await page.keyboard.press('Enter');
  const answer = page.locator('article').last();
  for (const part of ['Interpretation', 'Facts', 'Calculations', 'Unknown']) await expect(answer.getByRole('heading', { name: new RegExp(`^${part}`) })).toBeVisible();
  // The scripted model invents one number on purpose. It has to be caught.
  await expect(answer.locator('mark')).toHaveText('123456.78');
  await expect(answer).toContainText('not in the evidence');
  await page.getByRole('button', { name: 'New', exact: true }).click();
  await page.getByRole('button', { name: /Why did Ethereum move today/ }).first().click();
  await expect(page.locator('article').last()).toContainText('Ethereum');
});

test('a watchlist can be created, filled, renamed and deleted', async ({ page }) => {
  await open(page, '/watchlists');
  await page.getByRole('button', { name: 'New list' }).click();
  await page.getByLabel('Name', { exact: true }).fill('Layer one');
  await page.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByRole('tab', { name: /Layer one/ })).toHaveAttribute('aria-selected', 'true');
  for (const text of ['cardano', 'avalanche']) {
    await page.getByPlaceholder('Add to Layer one').fill(text);
    await page.getByRole('option').first().click();
    await expect(page.getByRole('link', { name: new RegExp(text, 'i') })).toBeVisible();
  }
  await page.getByRole('button', { name: 'Move AVAX up' }).click();
  await expect(page.getByRole('listitem').filter({ hasText: 'AVAX' }).getByRole('button', { name: 'Move AVAX up' })).toBeDisabled();
  await page.getByRole('button', { name: 'Rename Layer one' }).click();
  await page.getByLabel('Name', { exact: true }).fill('L1');
  await page.getByRole('button', { name: 'Save' }).click();
  await page.getByRole('button', { name: 'Delete L1' }).click();
  await page.getByRole('button', { name: 'Delete list' }).click();
  await expect(page.getByRole('tab', { name: /L1/ })).toHaveCount(0);
});

test('an alert can be created, switched off and deleted', async ({ page }) => {
  await open(page, '/watchlists');
  await page.getByRole('button', { name: 'New alert', exact: true }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByPlaceholder('Name or symbol').fill('dogecoin');
  await dialog.getByRole('listbox').getByRole('option').first().click();
  await dialog.getByLabel('Price in USD').fill('5');
  await dialog.getByRole('button', { name: 'Create alert' }).click();
  await expect(dialog).toHaveCount(0);
  const alert = page.getByRole('listitem').filter({ hasText: 'DOGE: price rises to $5.00' });
  await alert.getByRole('switch').click();
  await expect(alert).toContainText('off');
  await alert.getByRole('button', { name: 'Delete alert' }).click();
  await expect(alert).toHaveCount(0);
});

test('the dashboard can be rearranged and remembers it', async ({ page }) => {
  await open(page, '/');
  await page.getByRole('button', { name: 'Customise' }).click();
  await page.getByRole('button', { name: 'Hide Volatility' }).click();
  await page.getByRole('button', { name: 'Largest coins' }).click();
  await page.getByRole('button', { name: 'Done' }).click();
  await page.waitForTimeout(800); // the layout is saved shortly after the last change
  await open(page, '/');
  await expect(page.getByRole('heading', { name: 'Volatility' })).toHaveCount(0);
  await expect(page.getByRole('heading', { name: 'Largest coins' })).toBeVisible();
  await page.getByRole('button', { name: 'Customise' }).click();
  await page.getByRole('button', { name: 'Reset layout' }).click();
  await expect(page.getByRole('heading', { name: 'Volatility' })).toBeVisible();
});

test('settings: appearance, refresh rate, source test and paper fees are saved', async ({ page }) => {
  await open(page, '/settings');
  const tone = (name: string) => page.getByRole('radio', { name }).or(page.getByRole('button', { name })).first();
  await tone('Blue / orange').click();
  await expect(page.locator('html')).toHaveAttribute('data-direction', 'blue-orange');
  await page.waitForTimeout(800);
  await open(page, '/settings');
  await expect(page.locator('html')).toHaveAttribute('data-direction', 'blue-orange');
  await tone('Green / red').click();
  await page.getByLabel(/News feeds/).selectOption('1800');
  await page.getByRole('listitem').filter({ hasText: 'Kraken' }).getByRole('button', { name: 'Test' }).click();
  await expect(page.getByRole('listitem').filter({ hasText: 'Kraken' })).toContainText('Test:');
  await page.getByLabel('Stock fee, %').fill('0.02');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await open(page, '/settings');
  await expect(page.getByLabel('Stock fee, %')).toHaveValue('0.02');
  await expect(page.getByLabel(/News feeds/)).toHaveValue('1800');
});

test('exports and the backup download as files', async ({ page, request }) => {
  await open(page, '/settings');
  const csv = await (await request.get('/api/export/fills')).text();
  expect(csv.split('\n')[0]).toContain('price');
  const [file] = await Promise.all([page.waitForEvent('download'), page.getByRole('link', { name: 'Download a backup now' }).click()]);
  expect(file.suggestedFilename()).toMatch(/\.db$/);
});
