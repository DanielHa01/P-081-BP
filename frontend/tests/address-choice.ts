import type { Page } from '@playwright/test';

/** C2 exposes candidates as radios and C3 exposes them in the slot's combobox. */
export async function pickAddress(page: Page, label: 'Điểm đón' | 'Điểm đến', candidate: string | RegExp) {
  const name = candidate;
  const field = page.getByRole('combobox', { name: label, exact: true });
  if (await field.isVisible()) {
    await field.focus();
    await page.getByRole('option', { name, exact: typeof name === 'string' }).click();
  } else {
    await page.getByRole('radio', { name, exact: typeof name === 'string' }).click();
  }
}
