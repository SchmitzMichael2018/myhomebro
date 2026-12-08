import { expect, test } from '@playwright/test';

for (const priorProject of [false, true]) {
  test(`fictional mobile cart survives sign-in ${priorProject ? 'with a prior draft' : 'for a new customer'}`, async ({
    page,
  }) => {
    const catalog = [
      {
        id: 'multi-page',
        name: 'Standard',
        scope: 'Up to four pages',
        one_time_cents: 95000,
        monthly_cents: 0,
      },
      {
        id: 'custom-ordering',
        name: 'Custom work',
        scope: 'By quote',
        one_time_cents: null,
        monthly_cents: null,
      },
    ];
    await page.setViewportSize({ width: 375, height: 812 });
    await page.route('**/website-service-projects/quote_catalog/', (route) =>
      route.fulfill({ json: { enabled: true, items: catalog } })
    );
    await page.route('**/website-service-projects/', async (route) => {
      if (route.request().method() === 'GET')
        return route.fulfill({
          json: priorProject
            ? [
                {
                  id: 17,
                  business_name: 'Fictional Prior Bakery',
                  status: 'brief',
                  status_label: 'Preparing your brief',
                },
              ]
            : [],
        });
      expect(route.request().method()).toBe('POST');
      const input = route.request().postDataJSON();
      expect(input.quote_items).toEqual(['multi-page', 'custom-ordering']);
      expect(input).not.toHaveProperty('quote_snapshot');
      return route.fulfill({
        status: 201,
        json: {
          ...input,
          id: 61,
          status: 'brief',
          status_label: 'Preparing your brief',
          quote_snapshot: {
            items: catalog,
            one_time_cents: 95000,
            monthly_cents: 0,
          },
        },
      });
    });
    await page.goto(
      priorProject
        ? '/webdesign/dashboard'
        : '/webdesign/dashboard?template=restaurant-food'
    );
    const packageOption = page.getByRole('checkbox', {
      name: /Standard/,
    });
    const customOption = page.getByRole('checkbox', {
      name: /Custom work/,
    });
    await packageOption.click();
    await expect(packageOption).toBeChecked();
    await customOption.click();
    await expect(customOption).toBeChecked();
    await expect(page.getByText(/Estimated one-time subtotal/)).toContainText(
      '$950.00'
    );
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth)
    ).toBeLessThanOrEqual(375);
    const redirect = await page
      .getByRole('link', { name: 'Create an account' })
      .getAttribute('href');
    const next = new URL(redirect, page.url()).searchParams.get('next');
    expect(next).toContain('quote=custom-ordering');
    // Model the redirect from the existing authentication flow with a local fixture token.
    await page.evaluate(() =>
      sessionStorage.setItem('access_token', 'offline-test-only')
    );
    await page.goto(next);
    await expect(
      page.getByRole('checkbox', { name: /Standard/ })
    ).toBeChecked();
    await expect(
      page.getByRole('checkbox', { name: /Custom work/ })
    ).toBeChecked();
    await expect(page.getByLabel('Business name', { exact: true })).toBeEmpty();
    if (priorProject)
      await expect(
        page.getByRole('button', { name: /Fictional Prior Bakery/ })
      ).toBeVisible();
    await page
      .getByLabel('Business name', { exact: true })
      .fill('Fictional Cedar Kitchen');
    await page.getByTestId('website-save-brief').click();
    await expect(
      page.getByRole('button', { name: 'Request a quote' })
    ).toBeVisible();
  });
}

test('retired menu quote link opens the existing draft without selecting the editor', async ({ page }) => {
  await page.addInitScript(() => sessionStorage.setItem('access_token', 'offline-test-only'));
  await page.route('**/website-service-projects/quote_catalog/', route => route.fulfill({
    json: { enabled: true, items: [{
      id: 'static-menu', name: 'Static restaurant menu', scope: 'A static menu page.',
      one_time_cents: 12500, monthly_cents: 0,
    }] },
  }));
  await page.route('**/website-service-projects/', route => route.fulfill({
    json: [{ id: 17, business_name: 'Fictional Prior Bakery', status: 'brief',
      status_label: 'Preparing your brief' }],
  }));

  await page.goto('/webdesign/dashboard?quote=menu-editor');
  await expect(page.getByLabel('Business name', { exact: true })).toHaveValue('Fictional Prior Bakery');
  await expect(page.getByRole('checkbox', { name: /Static restaurant menu/ })).not.toBeChecked();
  await expect(page.getByRole('checkbox', { name: /menu setup|self-service/i })).toHaveCount(0);
});

test('standalone action tracking separates the required analytics setup fee', async ({ page }) => {
  await page.route('**/website-service-projects/quote_catalog/', route => route.fulfill({ json: {
    enabled: true,
    items: [
      { id: 'analytics', name: 'Basic Analytics', one_time_cents: 9500, included_with_standard: true },
      { id: 'action-tracking', name: 'Lead & Action Tracking', one_time_cents: 17500, upgrade_cents: 8000 },
    ],
  } }));
  await page.goto('/webdesign/dashboard?quote-path=build');
  await page.getByRole('checkbox', { name: /^Lead & Action Tracking.*\$80\.00/ }).check();
  const subtotal = page.getByText(/Estimated one-time subtotal/);
  await expect(page.getByRole('checkbox', { name: /Basic Analytics.*\$95\.00.*required for tracking/ })).toBeChecked();
  await expect(subtotal).toContainText('$175.00');
  await page.getByRole('checkbox', { name: 'Basic Analytics is already set up' }).check();
  await expect(subtotal).toContainText('$80.00');
});

for (const includeCare of [false, true]) {
  test(`mobile restaurant quote keeps its price through sign-in (Care: ${includeCare})`, async ({ page }) => {
    const catalog = [
      { id: 'multi-page', name: 'Standard', package: true, one_time_cents: 95000 },
      { id: 'menu-entry', name: 'Menu data entry', restaurant: true, one_time_cents: 12000 },
      { id: 'action-tracking', name: 'Lead & Action Tracking', one_time_cents: 17500, upgrade_cents: 8000 },
      { id: 'care', name: 'Website Care', one_time_cents: 0, monthly_cents: 4900 },
    ];
    const selected = ['multi-page', 'menu-entry', 'action-tracking', ...(includeCare ? ['care'] : [])];
    const prior = { id: 17, business_name: 'Existing draft', status: 'brief' };
    const subtotal = page.getByText(/Estimated one-time subtotal/);
    const businessType = page.getByRole('combobox', { name: 'Business type', exact: true });
    const menuEntry = page.getByRole('checkbox', { name: /Menu data entry/ });
    const monthly = includeCare ? '$49.00/month' : '$0.00/month';
    let finishLoading;
    const projectsLoaded = new Promise(resolve => { finishLoading = resolve; });
    let created = 0;
    await page.setViewportSize({ width: 390, height: 844 });
    await page.route('**/website-service-projects/quote_catalog/', route =>
      route.fulfill({ json: { enabled: true, items: catalog } }));
    await page.route('**/auth/login/', route => route.fulfill({ json: { access: 'offline-test-only' } }));
    await page.route('**/website-service-projects/', async route => {
      if (route.request().method() === 'GET') {
        await projectsLoaded;
        return route.fulfill({ json: [prior] });
      }
      expect(route.request().method()).toBe('POST');
      const input = route.request().postDataJSON();
      expect(input).toMatchObject({ business_type: 'restaurant', quote_items: selected });
      created += 1;
      return route.fulfill({ status: 201, json: {
        ...input, id: 61, status: 'brief',
        quote_snapshot: { path: 'build', selected_ids: selected, one_time_cents: 115000, monthly_cents: includeCare ? 4900 : 0 },
      } });
    });

    await page.goto('/webdesign/dashboard?quote-path=build');
    if (includeCare) await businessType.selectOption('restaurant');
    await page.getByRole('checkbox', { name: /^Standard/ }).click();
    await menuEntry.click();
    await page.getByRole('checkbox', { name: /^Lead & Action Tracking/ }).click();
    if (includeCare) await page.getByRole('checkbox', { name: /^Website Care/ }).click();
    await expect(businessType).toHaveValue('restaurant');
    await expect(subtotal).toContainText('$1,150.00');
    await expect(subtotal).toContainText(monthly);
    await page.getByTestId('login-email-input').fill('customer@example.test');
    await page.getByTestId('login-password-input').fill('Fictional-login!');
    await page.getByTestId('login-submit-button').click();

    try {
      await expect(page.getByText('Loading your website projects…')).toBeVisible();
      await expect(subtotal).toHaveCount(0);
    } finally {
      finishLoading();
    }
    await expect(subtotal).toContainText('$1,150.00');
    await expect(subtotal).toContainText(monthly);
    await expect(businessType).toHaveValue('restaurant');
    await expect(menuEntry).toBeChecked();
    await expect(page.getByRole('button', { name: /Existing draft/ })).toBeVisible();
    const name = page.getByLabel('Business name', { exact: true });
    await expect(name).toBeEmpty();
    await name.fill('Fictional Cedar Kitchen');
    await page.getByTestId('website-save-brief').click();
    await expect(page.getByRole('button', { name: 'Request a quote' })).toBeVisible();
    expect(created).toBe(1);

    await businessType.selectOption('contractor');
    await expect(page.getByRole('status').filter({ hasText: 'Removed Menu data entry for this business type.' })).toBeVisible();
    await expect(menuEntry).toHaveCount(0);
    await expect(subtotal).toContainText('$1,030.00');
    await expect(subtotal).toContainText(monthly);
  });
}

test('website registration returns to the selected quote without property setup', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.route('**/website-service-projects/quote_catalog/', route =>
    route.fulfill({ json: { enabled: true, items: [{
      id: 'menu-entry', name: 'Menu data entry', restaurant: true, one_time_cents: 12000,
    }] } }));
  await page.route('**/website-service-projects/', route => route.fulfill({ json: [] }));
  await page.route('**/projects/customer-portal/account/', route => route.abort());

  await page.goto('/webdesign/dashboard?quote-path=build');
  await page.getByRole('combobox', { name: 'Business type', exact: true }).selectOption('restaurant');
  await page.getByRole('checkbox', { name: /Menu data entry/ }).click();
  const quote = new URL(page.url());
  await page.route('**/accounts/auth/verification/status/', route =>
    route.fulfill({ json: {
      email_verified: true, phone_verified: false, role: 'customer',
      continuation: quote.pathname + quote.search,
    } }));
  await page.getByRole('link', { name: 'Create an account' }).click();
  await expect(page.getByRole('heading', { name: 'Create your website quote account.' })).toBeVisible();
  await expect(page.getByTestId('customer-account-create-form')).toBeVisible();
  await expect(page.getByText('Add property', { exact: true })).toHaveCount(0);
  const registration = new URL(page.url());
  expect(registration.pathname).toBe('/create-account');
  expect(registration.searchParams.get('next')).toBe(quote.pathname + quote.search);
  await page.route('**/accounts/auth/verification/confirm-phone/', route =>
    route.fulfill({ json: { role: 'customer', access: 'offline-test-only', continuation: quote.pathname + quote.search } }));
  await page.goto('/verify-account?verification_session=fictional');
  await expect(page.getByRole('main')).toHaveClass(/website-quote-verification/);
  await page.getByTestId('phone-verification-code').fill('123456');
  await page.getByRole('button', { name: 'Verify mobile and continue' }).click();
  await expect(page).toHaveURL(quote.href);
  await expect(page.getByRole('checkbox', { name: /Menu data entry/ })).toBeChecked();
});
