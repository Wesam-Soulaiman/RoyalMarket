import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test';

const adminUrl = process.env.E2E_ADMIN_URL ?? 'http://localhost:5173';
const password = process.env.E2E_PASSWORD ?? 'RoyalMarket-E2E#2026';
const adminPhone = '+963944000902';

test('product images can be selected and previewed before the product is created', async ({
  browser,
}) => {
  const context = await createArabicContext(browser);

  try {
    const page = await context.newPage();
    await login(page);
    await page.goto('/catalog/products');
    await page.getByRole('button', { name: 'إضافة منتج' }).click();

    const dialog = page.getByRole('dialog', { name: 'إضافة منتج' });
    let createRequests = 0;
    page.on('request', (request) => {
      const path = new URL(request.url()).pathname;
      if (request.method() === 'POST' && path.endsWith('/catalog/products/')) createRequests += 1;
    });

    await dialog.locator('input[type="file"]').setInputFiles({
      name: 'product-before-save.png',
      mimeType: 'image/png',
      buffer: Buffer.from(
        'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
        'base64',
      ),
    });

    await expect(dialog.getByRole('img', { name: 'product-before-save.png' })).toBeVisible();
    await expect(dialog.getByText('الصورة الرئيسية')).toBeVisible();
    expect(createRequests).toBe(0);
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
