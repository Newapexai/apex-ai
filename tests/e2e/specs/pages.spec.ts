import AxeBuilder from '@axe-core/playwright';
import { expect, open, PAGES, test } from './base';

for (const [name, [path, heading]] of Object.entries(PAGES)) {
  test(`${name} opens, fits the screen and is accessible`, async ({ page }) => {
    await open(page, path);
    await expect(page.getByRole('heading', { level: 1, name: heading })).toHaveCount(1);
    await expect(page.getByText('Simulated data. Every price')).toBeVisible();
    // Nothing may stick out of the content area. Tables and tab bars that scroll by themselves are fine.
    const sticking = await page.evaluate(() => {
      const main = document.querySelector('main')!;
      const right = main.getBoundingClientRect().right + 1;
      const scrolls = (e: Element | null): boolean => !!e && e !== main && (/(auto|scroll|hidden|clip)/.test(getComputedStyle(e).overflowX) || scrolls(e.parentElement));
      return [...main.querySelectorAll('*')].filter((e) => e.getBoundingClientRect().right > right && !scrolls(e)).map((e) => `${e.tagName} ${e.className}`.slice(0, 90));
    });
    expect(sticking).toEqual([]);
    expect(await page.evaluate(() => document.documentElement.scrollHeight - window.innerHeight)).toBeLessThanOrEqual(0);
    const axe = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']).analyze();
    expect(axe.violations.map((v) => `${v.id}: ${v.nodes.length}x ${v.nodes[0]!.html.slice(0, 160)} ${v.nodes[0]!.failureSummary?.split('\n')[1] ?? ''}`)).toEqual([]);
  });
}

test('an unknown address explains itself', async ({ page }) => {
  await page.goto('/nothing-here');
  await expect(page.getByRole('link', { name: /dashboard/i }).last()).toBeVisible();
});
