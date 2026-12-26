import { expect, open, test } from './base';

// A request that came through a proxy is never treated as "this PC", so this stands for a phone in the network.
const REMOTE = { 'x-forwarded-for': '192.168.1.50' };

test('a phone has to be paired once and can be removed again', async ({ page, browser, request, problems }) => {
  const phone = await browser.newContext({ extraHTTPHeaders: REMOTE, viewport: { width: 393, height: 659 }, hasTouch: true, isMobile: true });
  const p = await phone.newPage();
  await p.goto('/');
  await expect(p.getByLabel('Code')).toBeVisible();
  expect((await phone.request.get('/api/paper')).status()).toBe(401);

  const wrong = p.getByLabel('Code');
  await wrong.fill('AAAA-AAAA');
  await p.getByRole('button', { name: /pair|connect/i }).click();
  await expect(p.getByText(/code/i).last()).toBeVisible();

  await open(page, '/settings#devices');
  await page.getByRole('button', { name: 'Pair a device' }).click();
  const code = (await page.locator('#devices .wide').innerText()).trim();
  await p.getByLabel('Code').fill(code);
  await p.getByLabel('Name of this device').fill('Test iPhone');
  await p.getByRole('button', { name: /pair|connect/i }).click();
  await expect(p.getByRole('heading', { level: 1, name: 'Dashboard' })).toBeVisible();
  await expect(p.getByRole('navigation', { name: 'Main' })).toBeVisible();
  const cookie = (await phone.cookies()).find((c) => c.name.includes('apex'))!;
  expect(cookie.httpOnly && cookie.sameSite === 'Strict').toBe(true);
  // A paired device may read and trade on paper, but it cannot invite others or take the whole database.
  expect((await phone.request.get('/api/paper')).status()).toBe(200);
  expect((await phone.request.post('/api/access/code', { headers: { origin: 'http://127.0.0.1:8799' } })).status()).toBe(403);
  expect((await phone.request.get('/api/backup')).status()).toBe(403);

  await expect(page.locator('#devices')).toContainText('Test iPhone');
  await page.getByRole('button', { name: 'Remove Test iPhone' }).click();
  await page.getByRole('button', { name: 'Remove device' }).click();
  await expect(page.locator('#devices')).not.toContainText('Test iPhone');
  expect((await phone.request.get('/api/paper')).status()).toBe(401);
  await phone.close();
  expect((await request.get('/api/paper')).status()).toBe(200);
  problems.length = 0;
});

test('without a connection the last data stays readable and says how old it is', async ({ browser }) => {
  const context = await browser.newContext({ serviceWorkers: 'allow', viewport: { width: 393, height: 659 }, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  await open(page, '/crypto');
  await page.evaluate(() => navigator.serviceWorker.ready);
  await page.reload();
  await open(page, '/crypto');
  await context.setOffline(true);
  await page.reload();
  await expect(page.getByRole('heading', { level: 1, name: 'Crypto' })).toBeVisible();
  await expect(page.getByText('Bitcoin').first()).toBeVisible();
  await expect(page.getByText('Offline').first()).toBeVisible();
  // Nothing private or changing is kept in the cache.
  const kept = await page.evaluate(async () => (await (await caches.open('apex-data-v1')).keys()).map((r) => new URL(r.url).pathname));
  expect(kept.filter((k) => /access\/(?!me)|backup|export|push|events/.test(k))).toEqual([]);
  await context.setOffline(false);
  await page.reload();
  await expect(page.getByText('Offline')).toHaveCount(0);
  await context.close();
});

test('the app can be installed on the Home Screen', async ({ request }) => {
  const manifest = await (await request.get('/manifest.webmanifest')).json();
  expect(manifest).toMatchObject({ display: 'standalone', start_url: '/' });
  for (const icon of [...manifest.icons.map((i: { src: string }) => i.src), '/apple-touch-icon.png']) {
    const r = await request.get(icon);
    expect(r.status(), icon).toBe(200);
    expect(r.headers()['content-type']).toBe('image/png');
  }
  expect((await request.get('/sw.js')).headers()['content-type']).toContain('javascript');
});
