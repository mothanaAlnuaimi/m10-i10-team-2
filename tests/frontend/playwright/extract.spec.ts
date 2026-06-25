// Frontend lead — Playwright smoke test for /extract.
// Verifies the page renders, accepts input, and displays typed entity
// results from the api service.
import { test, expect } from '@playwright/test';

test('extract page renders and returns entities', async ({ page }) => {
  await page.goto('/extract');

  await expect(page.getByRole('heading', { name: /extract/i })).toBeVisible();

  const textarea = page.getByPlaceholder('Paste text to extract named entities from...');
  await textarea.fill('Marco Polo traveled to China in the thirteenth century.');

  const submitButton = page.getByRole('button', { name: /extract/i });
  await submitButton.click();

  // Either entities render or a typed error renders — both prove the
  // page wired the request/response cycle correctly. We assert on the
  // happy path since the stack is expected to be seeded and healthy.
  const firstEntity = page.getByTestId('entity-span').first();
  await expect(firstEntity).toBeVisible({ timeout: 15000 });

  const entityCount = await page.getByTestId('entity-span').count();
  expect(entityCount).toBeGreaterThan(0);
});
