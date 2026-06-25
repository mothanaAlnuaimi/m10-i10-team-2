// Frontend lead — Playwright smoke test for /rag.
// Verifies the page renders, accepts the seeded question, and renders
// a cited answer with at least one [N]-style citation marker.
import { test, expect } from '@playwright/test';

test('rag page renders cited answer', async ({ page }) => {
  await page.goto('/rag');

  await expect(page.getByRole('heading', { name: /rag/i })).toBeVisible();

  const input = page.getByPlaceholder('Ask a recipe question...');
  await input.fill('Find Sichuan recipes that use ginger');

  const askButton = page.getByRole('button', { name: /ask/i });
  await askButton.click();

  const answer = page.getByTestId('rag-answer');
  await expect(answer).toBeVisible({ timeout: 15000 });

  const citationMarkers = page.getByTestId('citation-marker');
  await expect(citationMarkers.first()).toBeVisible();

  const citationCount = await citationMarkers.count();
  expect(citationCount).toBeGreaterThan(0);
});
