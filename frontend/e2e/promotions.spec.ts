import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test';

const adminUrl = process.env.E2E_ADMIN_URL ?? 'http://localhost:5173';
const password = process.env.E2E_PASSWORD ?? 'RoyalMarket-E2E#2026';
const adminPhone = '+963944000902';

test('administrator opens seeded promotions and coupons without runtime failures', async ({
  browser,
}) => {
  const runtimeFailures: string[] = [];
  const context = await createArabicContext(browser);

  try {
    const page = await context.newPage();
    monitorRuntime(page, runtimeFailures);
    await login(page);
    await page.goto('/marketing/promotions');

    await expect(page.getByRole('heading', { level: 2, name: 'العروض والكوبونات' })).toBeVisible();
    await expect(page.getByText('عرض رويال ماركت الترحيبي')).toBeVisible();
    await page.getByRole('tab', { name: 'الكوبونات' }).click();
    await expect(page.getByText('ROYAL10')).toBeVisible();
    await expect(page.getByText('كوبون رويال 10')).toBeVisible();
    expect(runtimeFailures).toEqual([]);
  } finally {
    await context.close();
  }
});

async function createArabicContext(browser: Browser): Promise<BrowserContext> {
  const context = await browser.newContext({ baseURL: adminUrl, locale: 'ar-SY' });
  await context.addInitScript(() => {
    if (window.location.protocol === 'about:') return;
    localStorage.clear();
    localStorage.setItem('royalmarket-language', 'ar');
  });
  return context;
}

async function login(page: Page): Promise<void> {
  await page.goto('/login');
  await page.getByLabel('رقم الهاتف').fill(adminPhone);
  await page.getByRole('textbox', { name: 'كلمة المرور', exact: true }).fill(password);
  await page.getByRole('button', { name: 'تسجيل الدخول' }).click();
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
