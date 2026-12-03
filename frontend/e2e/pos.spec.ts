import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test';

const posUrl = process.env.E2E_POS_URL ?? 'http://localhost:5176';
const password = process.env.E2E_PASSWORD ?? 'RoyalMarket-E2E#2026';
const adminPhone = '+963944000902';
const seededBarcode = '6210000000001';

test('cashier completes a cash sale and closes the shift', async ({ browser }) => {
  const runtimeFailures: string[] = [];
  const context = await createEnglishContext(browser);

  try {
    const page = await context.newPage();
    monitorRuntime(page, runtimeFailures);
    await login(page);
    await openShiftIfNeeded(page);

    const barcodeInput = page.getByPlaceholder('Scan barcode, then press Enter');
    await expect(barcodeInput).toBeVisible();
    await barcodeInput.fill(seededBarcode);
    await barcodeInput.press('Enter');

    await expect(page.getByText('Noura Dishwashing Liquid').first()).toBeVisible();
    await page.getByRole('button', { name: /Pay/ }).click();
    await expect(page.getByRole('heading', { name: 'Collect payment' })).toBeVisible();
    await page.getByRole('button', { name: 'Complete and print' }).click();

    await expect(page.getByRole('heading', { name: 'Sale completed' })).toBeVisible();
    await expect(page.getByText('Sales receipt')).toBeVisible();
    await page.getByRole('button', { name: 'Close', exact: true }).click();

    await page.getByRole('button', { name: 'Return', exact: true }).click();
    await expect(page.getByRole('heading', { name: 'Return a POS sale' })).toBeVisible();
    await page.getByLabel('Receipt number or barcode').fill(seededBarcode);
    await page.getByRole('button', { name: 'Search', exact: true }).click();
    await page.locator('.return-search-row:not([disabled])').first().click();
    await page.getByLabel('Return quantity').fill('1');
    await page.getByLabel('Return reason').fill('E2E sale return');
    await page.getByRole('button', { name: 'Confirm return and refund' }).click();
    await expect(page.getByRole('heading', { name: 'Return completed' })).toBeVisible();
    await expect(page.getByText('Cash return receipt')).toBeVisible();
    await page.getByRole('button', { name: 'Close', exact: true }).click();

    await page.getByRole('button', { name: 'Close shift' }).click();
    await expect(page.getByRole('heading', { name: 'Close POS shift' })).toBeVisible();
    await page.getByRole('button', { name: 'Confirm shift close' }).click();
    await expect(page.getByRole('heading', { name: 'Open a new shift' })).toBeVisible();
    expect(runtimeFailures).toEqual([]);
  } finally {
    await context.close();
  }
});

async function createEnglishContext(browser: Browser): Promise<BrowserContext> {
  const context = await browser.newContext({ baseURL: posUrl, locale: 'en-GB' });
  await context.addInitScript(() => {
    if (window.location.protocol === 'about:') return;
    localStorage.clear();
    localStorage.setItem('royalmarket-pos-language', 'en');
  });
  return context;
}

async function login(page: Page): Promise<void> {
  await page.goto('/');
  await page.getByLabel('Phone number').fill(adminPhone);
  await page.getByLabel('Password').fill(password);
  await page.getByRole('button', { name: 'Open POS' }).click();
  await expect(page.getByText('Royal Market POS')).toBeVisible();
}

async function openShiftIfNeeded(page: Page): Promise<void> {
  const openShiftHeading = page.getByRole('heading', { name: 'Open a new shift' });
  if (await openShiftHeading.isVisible()) {
    await page.getByLabel('Opening cash (SYP)').fill('100000');
    await page.getByRole('button', { name: 'Open shift and start selling' }).click();
  }
  await expect(page.getByRole('heading', { name: 'Current sale' })).toBeVisible();
}

function monitorRuntime(page: Page, failures: string[]): void {
  page.on('pageerror', (error) => failures.push(`pageerror: ${error.message}`));
  page.on('response', (response) => {
    if (response.status() >= 500 && response.url().startsWith('http://localhost:')) {
      failures.push(`${response.status()} ${response.request().method()} ${response.url()}`);
    }
  });
}
