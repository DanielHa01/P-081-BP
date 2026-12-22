import { expect, test } from '@playwright/test';

test('mobile theme reveal transitions in both directions and restores focus', async ({ page }, info) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: 'no-preference', colorScheme: 'light' });
  await page.addInitScript(() => {
    const original = Element.prototype.animate;
    Element.prototype.animate = function (frames, options) {
      if (options && typeof options === 'object' && 'pseudoElement' in options && options.pseudoElement === '::view-transition-new(root)') {
        (window as unknown as { transitions: number }).transitions = ((window as unknown as { transitions: number }).transitions ?? 0) + 1;
      }
      return original.call(this, frames, options);
    };
  });
  await page.goto('/dev/login');
  const trigger = page.getByRole('button', { name: 'Giao diện' });
  for (const [name, theme, count] of [['Tối', 'dark', 1], ['Sáng', 'light', 2]] as const) {
    await trigger.click();
    await page.getByRole('button', { name: new RegExp(name) }).click();
    await expect(page.locator('html')).toHaveAttribute('data-theme', theme);
    await expect(trigger).toBeFocused();
    await expect.poll(() => page.evaluate(() => (window as unknown as { transitions: number }).transitions)).toBe(count);
    await page.waitForTimeout(250);
    await page.screenshot({ path: info.outputPath(`mobile-${theme}.png`), animations: 'allow' });
    await page.waitForTimeout(400);
  }
});
