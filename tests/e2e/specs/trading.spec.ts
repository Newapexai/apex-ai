import { expect, open, test } from './base';

test.describe.configure({ mode: 'serial' });

test('buying shows the costs first and then creates a position', async ({ page }) => {
  await open(page, '/asset/crypto:litecoin');
  await page.getByRole('button', { name: 'Paper trade' }).click();
  const ticket = page.getByRole('dialog');
  await expect(ticket).toContainText('Simulation only');
  await ticket.getByLabel('Amount in USD').fill('1000');
  await expect(ticket).toContainText('Total cost');
  await expect(ticket).toContainText('$1,000.00');
  await ticket.getByRole('button', { name: /Buy LTC with virtual money/ }).click();
  await expect(ticket).toHaveCount(0);
  await expect(page.getByText('Your paper position')).toBeVisible();
});

test('an order larger than the cash is refused', async ({ page }) => {
  await open(page, '/asset/crypto:litecoin');
  await page.getByRole('button', { name: 'Paper trade' }).click();
  await page.getByRole('dialog').getByLabel('Amount in USD').fill('99999999');
  await expect(page.getByRole('dialog')).toContainText(/not enough|only .* available|exceeds/i);
  await expect(page.getByRole('button', { name: /Buy LTC/ })).toBeDisabled();
});

test('a limit order waits and can be cancelled', async ({ page }) => {
  await open(page, '/asset/crypto:litecoin');
  await page.getByRole('button', { name: 'Paper trade' }).click();
  const ticket = page.getByRole('dialog');
  await ticket.getByRole('radio', { name: 'Limit' }).or(ticket.getByRole('button', { name: 'Limit', exact: true })).first().click();
  await ticket.getByLabel('Amount in USD').fill('500');
  await ticket.getByLabel('Limit price in USD').fill('10');
  await expect(ticket).toContainText('stays open until the price reaches your limit');
  await ticket.getByRole('button', { name: /Buy LTC/ }).click();
  await expect(ticket).toHaveCount(0);
  await open(page, '/paper');
  const order = page.getByRole('listitem').filter({ hasText: 'LTC' }).filter({ hasText: 'Cancel' });
  await expect(order).toHaveCount(1);
  await order.getByRole('button', { name: 'Cancel' }).click();
  await expect(order).toHaveCount(0);
});

test('selling everything closes the position and books the result', async ({ page }) => {
  await open(page, '/paper');
  const row = page.getByRole('table', { name: 'Open positions' }).getByRole('row').filter({ hasText: 'LTC' });
  await row.getByRole('button', { name: 'Sell' }).click();
  const ticket = page.getByRole('dialog');
  await ticket.getByRole('button', { name: '100%' }).click();
  await expect(ticket).toContainText('You receive');
  await ticket.getByRole('button', { name: /Sell LTC/ }).click();
  await expect(ticket).toHaveCount(0);
  await expect(row).toHaveCount(0);
  await expect(page.getByRole('table', { name: 'Trades' }).getByRole('row').nth(1)).toContainText(/Sold .* LTC/);
});

test('a backtest runs, compares with buy and hold, and can be deleted', async ({ page }) => {
  await open(page, '/backtest');
  await page.getByLabel('Start from').selectOption({ index: 1 });
  await page.getByLabel('Name', { exact: true }).fill('My e2e strategy');
  await page.getByRole('button', { name: 'Run backtest' }).click();
  await expect(page.getByText(/The strategy made/)).toBeVisible();
  await expect(page.getByRole('heading', { name: /My e2e strategy/ })).toBeVisible();
  await expect(page.getByText('Against buy and hold')).toBeVisible();
  await page.getByRole('button', { name: 'Delete run My e2e strategy' }).click();
  await expect(page.getByRole('button', { name: 'Delete run My e2e strategy' })).toHaveCount(0);
});

test('a strategy that never sells is refused with a reason', async ({ page, problems }) => {
  await open(page, '/backtest');
  await page.getByLabel('Name', { exact: true }).fill('No exit');
  const exit = page.getByRole('group', { name: /Sell when/ });
  while (await exit.getByRole('button', { name: 'Remove condition' }).count()) await exit.getByRole('button', { name: 'Remove condition' }).first().click();
  await page.getByRole('button', { name: 'Run backtest' }).click();
  await expect(page.getByRole('alert').first()).toContainText(/exit|sell/i);
  problems.length = 0; // the refused request is logged by the browser
});

test('forecasts are recorded and cannot be changed', async ({ page, request }) => {
  await open(page, '/lab');
  await expect(page.getByText(/forecasts checked/)).toBeVisible();
  const before = await (await request.get('/api/lab/predictions?limit=1')).json();
  await page.getByRole('button', { name: 'Record forecast' }).click();
  await expect(page.getByText(/^Recorded:/)).toBeVisible();
  const after = await (await request.get('/api/lab/predictions?limit=1')).json();
  expect(after[0].id).toBeGreaterThan(before[0].id);
  for (const method of ['PUT', 'PATCH', 'DELETE']) expect((await request.fetch(`/api/lab/predictions/${after[0].id}`, { method })).status()).toBeGreaterThanOrEqual(400);
});
