import { expect, test } from '@playwright/test';

test('customer proposal shows the accepted tax basis and separates monthly Care', async ({ page }) => {
  const pricing = {
    items: [
      { name: 'Standard', amount_cents: 95000 },
      { name: 'Menu data entry', amount_cents: 12000 },
      { name: 'Lead & Action Tracking', amount_cents: 8000 },
    ],
    monthly: [{ name: 'Website Care', amount_cents: 4900 }],
    tax_note: 'Fictional tax determination',
    tax_rate_bps: 825,
    taxable_base_cents: 92000,
    subtotal_cents: 115000,
    tax_cents: 7590,
    total_cents: 122590,
  };
  const project = {
    id: 74,
    status: 'review',
    business_name: 'Fictional Kitchen',
    payment_status: 'checkout',
    proposal_deliverables: 'Website setup',
    service_terms: 'Fictional service terms',
    refund_terms: 'Fictional refund terms',
    quoted_price_cents: pricing.total_cents,
    proposal_sent_at: '2026-12-01T12:00:00Z',
    proposal_pricing: { ...pricing, tax_note: 'Current proposal note' },
    accepted_pricing: pricing,
  };

  await page.addInitScript(() => sessionStorage.setItem('access_token', 'offline-test-only'));
  await page.route('**/website-service-projects/quote_catalog/', route =>
    route.fulfill({ json: { enabled: true, items: [] } }));
  await page.route('**/website-service-projects/', route =>
    route.fulfill({ json: [project] }));

  await page.goto('/webdesign/dashboard');
  await expect(page.getByText('$75.90 (8.25% on $920.00) · Fictional tax determination')).toBeVisible();
  await expect(page.getByText('$1,150.00', { exact: true })).toBeVisible();
  await expect(page.getByText('$1,225.90', { exact: true })).toBeVisible();
  await expect(page.getByText('Website Care: $49.00/month')).toBeVisible();
});
