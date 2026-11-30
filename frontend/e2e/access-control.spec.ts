import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test';

const adminUrl = process.env.E2E_ADMIN_URL ?? 'http://localhost:5173';
const password = process.env.E2E_PASSWORD ?? 'RoyalMarket-E2E#2026';
const adminPhone = '+963944000902';

test('administrator manages dynamic roles and employee assignments through the UI', async ({
  browser,
}) => {
  const runtimeFailures: string[] = [];
  const context = await createArabicContext(browser);

  try {
    const page = await context.newPage();
    monitorRuntime(page, runtimeFailures);
    await login(page);

    await page.goto('/access/roles');
    await expect(page.getByRole('heading', { level: 2, name: 'الأدوار والصلاحيات' })).toBeVisible();

    const accessRole = page.locator(
      '[data-testid="role-card"][data-role-name-en="E2E Access Management"]',
    );
    await expect(accessRole).toContainText('دور اختبار إدارة الصلاحيات');
    await accessRole.getByRole('button', { name: 'تعديل' }).click();

    const roleDialog = page.getByRole('dialog');
    const catalogPermission = roleDialog.getByRole('checkbox', {
      name: 'عرض الأقسام والعلامات التجارية',
    });
    const productsPermission = roleDialog.getByRole('checkbox', { name: 'عرض المنتجات' });
    await expect(catalogPermission).toBeChecked();
    await productsPermission.check();
    await roleDialog.getByRole('button', { name: 'حفظ الدور' }).click();
    await expect(roleDialog).toBeHidden();
    await expect(accessRole).toContainText('صلاحيتان');

    await page.goto('/access/employees');
    await expect(page.getByRole('heading', { level: 2, name: 'الموظفون' })).toBeVisible();

    const driver = page.locator('[data-testid="employee-card"][data-employee-code="E2E-DRIVER"]');
    await expect(driver).toContainText('سائق اختبار E2E');
    await driver.getByRole('button', { name: 'إدارة الأدوار' }).click();

    const employeeRolesDialog = page.getByRole('dialog');
    const accessAssignment = employeeRolesDialog.locator(
      '[data-testid="employee-role-card"][data-role-name-en="E2E Access Management"]',
    );
    if ((await accessAssignment.count()) > 0 && (await accessAssignment.getByText('نشط').count())) {
      await accessAssignment.getByRole('button', { name: 'سحب الدور' }).click();
      await expect(accessAssignment).toContainText('مسحوب');
    }

    await employeeRolesDialog.getByRole('combobox', { name: 'الدور' }).click();
    await page.getByRole('option', { name: 'دور اختبار إدارة الصلاحيات' }).click();
    await employeeRolesDialog.getByRole('button', { name: 'تعيين الدور' }).click();
    await expect(accessAssignment).toContainText('نشط');

    await accessAssignment.getByRole('button', { name: 'سحب الدور' }).click();
    await expect(accessAssignment).toContainText('مسحوب');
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
