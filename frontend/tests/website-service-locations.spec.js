import { expect, test } from '@playwright/test';

const catalog = [
  { id: 'multi-page', name: 'Standard', package: true, one_time_cents: 95000 },
  { id: 'hosted-checkout', name: 'Hosted checkout', one_time_cents: 25000 },
  { id: 'care', name: 'Website Care', one_time_cents: 0, monthly_cents: 4900 },
];

const locations = [
  ['Texas only', 'San Antonio, TX'],
  ['out of state', 'Tulsa, OK'],
  ['both', 'San Antonio, TX\nTulsa, OK'],
  ['not sure', 'Not sure yet'],
];

for (const [path, item, itemName, subtotal] of [
  ['build', 'multi-page', 'Standard', 95000],
  ['improve', 'hosted-checkout', 'Hosted checkout', 25000],
]) {
  for (const [scenario, answer] of locations) {
    test(`mobile ${path} brief preserves the quote and locations (${scenario})`, async ({ page }) => {
      let draft;
      const choices = [item, 'care'];
      const quote = {
        path,
        selected_ids: choices,
        items: catalog.filter(entry => choices.includes(entry.id)),
        one_time_cents: subtotal,
        monthly_cents: 4900,
      };
      await page.setViewportSize({ width: 375, height: 812 });
      await page.addInitScript(() => sessionStorage.setItem('access_token', 'offline-test-only'));
      await page.route('**/website-service-projects/quote_catalog/', route =>
        route.fulfill({ json: { enabled: true, items: catalog } }));
      await page.route('**/website-service-projects/', async route => {
        if (route.request().method() === 'GET') {
          return route.fulfill({ json: draft ? [draft] : [] });
        }
        const input = route.request().postDataJSON();
        expect(new Set(input.quote_items)).toEqual(new Set(choices));
        expect(input.quote_path).toBe(path);
        expect(input.business_locations).toBe('');
        draft = { ...input, id: 61, status: 'brief', quote_snapshot: quote };
        return route.fulfill({ status: 201, json: draft });
      });
      await page.route('**/website-service-projects/61/', async route => {
        const input = route.request().postDataJSON();
        expect(input.business_locations).toBe(answer);
        expect(input).not.toHaveProperty('quote_items');
        draft = { ...draft, ...input };
        return route.fulfill({ json: draft });
      });
      await page.route('**/website-service-projects/61/submit/', route => {
        expect(draft.business_locations).toBe(answer);
        expect(draft.quote_snapshot).toEqual(quote);
        draft = { ...draft, status: 'review', status_label: 'Brief under review' };
        return route.fulfill({ json: draft });
      });

      await page.goto(`/webdesign/dashboard?quote-path=${path}`);
      await page.getByRole('checkbox', { name: new RegExp(itemName) }).check();
      await page.getByRole('checkbox', { name: /Website Care/ }).check();
      await page.getByLabel('Business name', { exact: true }).fill('Fictional service business');
      await page.getByLabel('What do you want your website to do?').fill('Show our services.');
      await page.getByLabel('Public business contact information').fill('hello@example.test');
      if (path === 'improve') {
        await page.getByLabel('Current website (optional)').fill('https://example.test/');
      }

      const field = page.getByRole('textbox', { name: /Which business locations/ });
      const submit = page.getByRole('button', { name: 'Request a quote' });
      const estimate = page.getByText(/Estimated one-time subtotal/);
      const amount = path === 'build' ? '$950.00' : '$250.00';
      await expect(estimate).toContainText(amount);
      await page.getByTestId('website-save-brief').click();
      await expect(submit).toBeDisabled();
      await expect(page.getByText(/No street address needed/)).toBeVisible();
      await field.fill(answer);
      await page.getByTestId('website-save-brief').click();
      await expect(submit).toBeEnabled();

      await page.goto('/webdesign/dashboard?project=61');
      await expect(field).toHaveValue(answer);
      await expect(page.getByRole('checkbox', { name: new RegExp(itemName) })).toBeChecked();
      await expect(page.getByRole('checkbox', { name: /Website Care/ })).toBeChecked();
      await expect(estimate).toContainText(amount);
      await expect(estimate).toContainText('$49.00');
      await submit.click();
      await expect(page.getByRole('status')).toContainText('sent to MyHomeBro for review');
    });
  }
}
