import { expect, test } from '@playwright/test';

test('real Chromium reveal uses the selected origin and retains the latest preference', async ({ page }, info) => {
  await page.emulateMedia({ reducedMotion: 'no-preference', colorScheme: 'light' });
  await page.addInitScript(() => {
    document.addEventListener('click', (event) => { (window as unknown as { lastClick: { x: number; y: number } }).lastClick = { x: event.clientX, y: event.clientY }; }, true);
    const original = Element.prototype.animate;
    Element.prototype.animate = function (frames, options) {
      if (options && typeof options === 'object' && 'pseudoElement' in options && options.pseudoElement === '::view-transition-new(root)') {
        (window as unknown as { reveals: unknown[] }).reveals ??= [];
        (window as unknown as { reveals: unknown[] }).reveals.push({ frames, options });
      }
      return original.call(this, frames, options);
    };
  });
  await page.goto('/dev/login');
  expect(await page.evaluate(() => typeof document.startViewTransition)).toBe('function');
  await page.getByRole('button', { name: 'Giao diện' }).click();
  const dark = page.getByRole('button', { name: /Tối/ });
  await dark.click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await expect(page.getByRole('button', { name: 'Giao diện' })).toBeFocused();
  await expect.poll(() => page.evaluate(() => (window as unknown as { reveals?: unknown[] }).reveals?.length ?? 0)).toBe(1);
  await page.screenshot({ path: info.outputPath('reveal-start.png'), animations: 'allow' });
  await page.waitForTimeout(220);
  await page.screenshot({ path: info.outputPath('reveal-middle.png'), animations: 'allow' });
  await expect(page.locator('html')).not.toHaveClass(/theme-reveal/);
  await page.screenshot({ path: info.outputPath('reveal-end.png'), animations: 'allow' });
  const reveal = await page.evaluate(() => (window as unknown as { reveals: Array<{ frames: { clipPath: string[] }; options: { duration: number; easing: string } }> }).reveals[0]);
  expect(reveal.options.duration).toBe(750); expect(reveal.options.easing).toBe('ease-in-out');
  const origin = reveal.frames.clipPath[0].match(/at ([\d.]+)px ([\d.]+)px/);
  const click = await page.evaluate(() => (window as unknown as { lastClick: { x: number; y: number } }).lastClick);
  expect(Number(origin?.[1])).toBe(click.x);
  expect(Number(origin?.[2])).toBe(click.y);
  await page.getByRole('button', { name: 'Giao diện' }).click(); await page.getByRole('button', { name: /Sáng/ }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await expect.poll(() => page.evaluate(() => (window as unknown as { reveals?: unknown[] }).reveals?.length ?? 0)).toBe(2);
});

test('reduced motion and unavailable API change theme without a reveal', async ({ page }) => {
  const clockStart = new Date('2026-12-02T00:00:00Z');
  await page.clock.install({ time: clockStart });
  await page.emulateMedia({ reducedMotion: 'reduce', colorScheme: 'light' });
  const root = page.locator('html');
  await page.goto('/dev/login'); await page.getByRole('button', { name: 'Giao diện' }).click(); await page.getByRole('button', { name: /Tối/ }).click();
  await expect(root).toHaveAttribute('data-theme', 'dark');
  await expect(root).not.toHaveClass(/theme-reveal|theme-fallback/);
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  await page.evaluate(() => { Object.defineProperty(document, 'startViewTransition', { value: undefined, configurable: true }); });
  await page.getByRole('button', { name: 'Giao diện' }).click();
  await page.clock.pauseAt(new Date(clockStart.getTime() + 60_000));
  await page.getByRole('button', { name: /Sáng/ }).press('Enter');
  await expect(root).toHaveAttribute('data-theme', 'light');
  await expect(root).toHaveCSS('transition-duration', '0.75s, 0.75s, 0.75s');
  await page.clock.runFor(749);
  await expect(root).toHaveClass(/theme-fallback/);
  await page.clock.runFor(1);
  await expect(root).not.toHaveClass(/theme-fallback/);
});

test('same theme and keyboard choice keep focus and the latest preference', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'light' });
  await page.goto('/dev/login');
  const trigger = page.getByRole('button', { name: 'Giao diện' });
  await trigger.click(); await page.getByRole('button', { name: /Sáng/ }).click();
  await expect(page.locator('html')).not.toHaveClass(/theme-reveal/);
  await trigger.focus(); await page.keyboard.press('Enter');
  const dark = page.getByRole('button', { name: /Tối/ }); await dark.focus();
  await page.keyboard.press('Enter'); await expect(trigger).toBeFocused();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await trigger.click(); await page.getByRole('button', { name: /Sáng/ }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await expect(page.locator('html')).not.toHaveClass(/theme-reveal/);
  expect(await page.evaluate(() => localStorage.getItem('gsm08.theme'))).toBe('light');
});
