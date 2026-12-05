import { expect, test } from '@playwright/test';

test('fictional mobile cart survives a sign-in redirect and sends only catalog IDs', async ({ page }) => {
  const catalog = [
    { id: 'multi-page', name: 'Multi-page website', scope: 'Includes editing', one_time_cents: 95000, monthly_cents: 0 },
    { id: 'custom-ordering', name: 'Custom ordering', scope: 'By quote', one_time_cents: null, monthly_cents: null },
  ];
  await page.setViewportSize({ width: 375, height: 812 });
  await page.route('**/website-service-projects/quote_catalog/', route => route.fulfill({ json: { enabled: true, items: catalog } }));
  await page.route('**/website-service-projects/', async route => {
    if (route.request().method() === 'GET') return route.fulfill({ json: [] });
    const input = route.request().postDataJSON();
    expect(input.quote_items).toEqual(['multi-page', 'custom-ordering']);
    expect(input).not.toHaveProperty('quote_snapshot');
    return route.fulfill({ status: 201, json: {
      ...input, id: 61, status: 'brief', status_label: 'Preparing your brief',
      quote_snapshot: { items: catalog, one_time_cents: 95000, monthly_cents: 0 },
    } });
  });
  await page.goto('/webdesign/dashboard?template=restaurant-food');
  await page.getByRole('checkbox', { name: /Multi-page website/ }).check();
  await page.getByRole('checkbox', { name: /Custom ordering/ }).check();
  await expect(page.getByText(/Estimated one-time subtotal/)).toContainText('$950.00');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  const redirect = await page.getByRole('link', { name: 'Create an account' }).getAttribute('href');
  const next = new URL(redirect, page.url()).searchParams.get('next');
  expect(next).toContain('quote=custom-ordering');
  // Model the redirect from the existing authentication flow with a local fixture token.
  await page.evaluate(() => sessionStorage.setItem('access_token', 'offline-test-only'));
  await page.goto(next);
  await expect(page.getByRole('checkbox', { name: /Multi-page website/ })).toBeChecked();
  await expect(page.getByRole('checkbox', { name: /Custom ordering/ })).toBeChecked();
  await page.getByLabel('Business name', { exact: true }).fill('Fictional Cedar Kitchen');
  await page.getByTestId('website-save-brief').click();
  await expect(page.getByRole('button', { name: 'Request my quote' })).toBeVisible();
});
