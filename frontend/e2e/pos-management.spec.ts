import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test';

const adminUrl = process.env.E2E_ADMIN_URL ?? 'http://localhost:5173';
const password = process.env.E2E_PASSWORD ?? 'RoyalMarket-E2E#2026';
const adminPhone = '+963944000902';

test('administrator reviews POS reports and manages a register', async ({ browser }) => {
  const runtimeFailures: string[] = [];
  const context = await createEnglishContext(browser);

  try {
    const page = await context.newPage();
    monitorRuntime(page, runtimeFailures);
    await login(page);
    await page.goto('/sales/pos');

    await expect(page.getByRole('heading', { level: 2, name: 'POS management' })).toBeVisible();
    await expect(page.getByRole('tab', { name: 'Overview & reports' })).toBeVisible();
    await expect(page.getByText('POS-01').first()).toBeVisible();

    const [excelDownload] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: 'Export Excel' }).click(),
    ]);
    expect(excelDownload.suggestedFilename()).toMatch(/pos-report-.*\.xlsx$/);
    expect(await excelDownload.path()).not.toBeNull();

    const [pdfDownload] = await Promise.all([
      page.waitForEvent('download'),
      page.getByRole('button', { name: 'Export PDF' }).click(),
    ]);
    expect(pdfDownload.suggestedFilename()).toMatch(/pos-report-.*\.pdf$/);
    expect(await pdfDownload.path()).not.toBeNull();

    await page.getByRole('tab', { name: 'Registers' }).click();
    await expect(
      page.locator('[data-testid="pos-register-card"][data-register-code="POS-01"]'),
    ).toBeVisible();
    const registerCard = page.locator(
      '[data-testid="pos-register-card"][data-register-code="POS-E2E"]',
    );
    const registerExists = (await registerCard.count()) > 0;
    if (!registerExists) {
      await page.getByRole('button', { name: 'Add register' }).click();
    } else {
      await registerCard.getByRole('button', { name: 'Edit' }).click();
    }

    const dialog = page.getByRole('dialog');
    await expect(dialog).toBeVisible();
    await dialog.getByLabel('Register code').fill('POS-E2E');
    await dialog.getByLabel('Arabic name').fill('كاشير اختبار الإدارة');
    await dialog.getByLabel('English name').fill('E2E Admin Register');
    if (!registerExists) {
      await dialog.getByLabel('Branch').click();
      await page.getByRole('option').first().click();
      await dialog.getByLabel('Linked warehouse').click();
      await page.getByRole('option').first().click();
    }
    await dialog.getByRole('button', { name: 'Save' }).click();
    await expect(dialog).toBeHidden();
    await expect(registerCard).toContainText('E2E Admin Register');
    expect(runtimeFailures).toEqual([]);
  } finally {
    await context.close();
  }
});

async function createEnglishContext(browser: Browser): Promise<BrowserContext> {
  const context = await browser.newContext({ baseURL: adminUrl, locale: 'en-GB' });
  await context.addInitScript(() => {
    if (window.location.protocol === 'about:') return;
    localStorage.clear();
    localStorage.setItem('royalmarket-language', 'en');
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
