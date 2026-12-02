import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test';

const adminUrl = process.env.E2E_ADMIN_URL ?? 'http://localhost:5173';
const customerUrl = process.env.E2E_CUSTOMER_URL ?? 'http://localhost:5174';
const password = process.env.E2E_PASSWORD ?? 'RoyalMarket-E2E#2026';
const adminPhone = '+963944000902';

test('seeded banner is manageable and rendered on the public homepage', async ({ browser }) => {
  const runtimeFailures: string[] = [];
  const adminContext = await englishContext(browser, adminUrl);
  const customerContext = await englishContext(browser, customerUrl);

  try {
    const adminPage = await adminContext.newPage();
    monitorRuntime(adminPage, runtimeFailures);
    await login(adminPage);
    await adminPage.goto('/marketing/banners');
    await expect(
      adminPage.getByRole('heading', { level: 2, name: 'Homepage banners' }),
    ).toBeVisible();
    await expect(adminPage.getByText('Fresh groceries delivered fast')).toBeVisible();

    const customerPage = await customerContext.newPage();
    monitorRuntime(customerPage, runtimeFailures);
    await customerPage.goto('/');
    await expect(
      customerPage.getByRole('heading', { level: 1, name: 'Fresh groceries delivered fast' }),
    ).toBeVisible();
    const bannerImage = customerPage.getByRole('img', {
      name: 'Royal Market fast delivery offer',
    });
    await expect(bannerImage).toBeVisible();
    await expect(bannerImage).toHaveJSProperty('complete', true);
    expect(runtimeFailures).toEqual([]);
  } finally {
    await adminContext.close();
    await customerContext.close();
  }
});

async function englishContext(browser: Browser, baseURL: string): Promise<BrowserContext> {
  const context = await browser.newContext({ baseURL, locale: 'en-US' });
  await context.addInitScript(() => {
    if (window.location.protocol === 'about:') return;
    localStorage.clear();
    localStorage.setItem('royalmarket-language', 'en');
    localStorage.setItem('royalmarket-customer-language', 'en');
  });
  return context;
}

async function login(page: Page): Promise<void> {
  await page.goto('/login');
  await page.getByLabel('Phone number').fill(adminPhone);
  await page.getByRole('textbox', { name: 'Password', exact: true }).fill(password);
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page).not.toHaveURL(/\/login(?:\?|$)/);
}

function monitorRuntime(page: Page, failures: string[]): void {
  page.on('pageerror', (error) => failures.push(`pageerror: ${error.message}`));
  page.on('response', (response) => {
    if (response.status() >= 500 && response.url().startsWith('http://localhost:')) {
      failures.push(`${response.status()} ${response.request().method()} ${response.url()}`);
    }
  });
}
