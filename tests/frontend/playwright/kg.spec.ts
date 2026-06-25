// Frontend lead — Playwright smoke test for /kg.
// Verifies the page renders, accepts a supported question, and
// displays typed row results from the api service.
import { test, expect } from '@playwright/test';

test('kg page renders and returns rows', async ({ page }) => {
  await page.goto('/kg');

  await expect(page.getByRole('heading', { name: /knowledge graph/i })).toBeVisible();

  const input = page.getByPlaceholder('e.g. Find Sichuan recipes');
  await input.fill('Find Sichuan recipes');

  const askButton = page.getByRole('button', { name: /ask/i });
  await askButton.click();

  const firstRow = page.getByTestId('kg-row').first();
  await expect(firstRow).toBeVisible({ timeout: 15000 });

  const rowCount = await page.getByTestId('kg-row').count();
  expect(rowCount).toBeGreaterThan(0);
});
