import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test';

const adminUrl = process.env.E2E_ADMIN_URL ?? 'http://localhost:5173';
const customerUrl = process.env.E2E_CUSTOMER_URL ?? 'http://localhost:5174';
const password = process.env.E2E_PASSWORD ?? 'RoyalMarket-E2E#2026';
const customerPhone = '+963944000901';
const adminPhone = '+963944000902';
const driverPhone = '+963944000903';

interface StorefrontProduct {
  slug: string;
  name_ar: string;
  variants: Array<{
    is_default: boolean;
    sale_price_syp: string | null;
    offer_price_syp: string | null;
    available_quantity: string;
  }>;
}

interface ProductPage {
  results: StorefrontProduct[];
}

interface DeliveryZone {
  minimum_order_syp: string | null;
}

test('customer order reaches delivery and collection through the real UI', async ({
  browser,
  request,
}) => {
  const runtimeFailures: string[] = [];
  const contexts: BrowserContext[] = [];

  try {
    const productsResponse = await request.get(
      `${customerUrl}/api/v1/storefront/royal-market/products/?page=1&page_size=100`,
    );
    expect(productsResponse.ok()).toBeTruthy();
    const products = (await productsResponse.json()) as ProductPage;
    const zonesResponse = await request.get(
      `${customerUrl}/api/v1/storefront/royal-market/delivery-zones/`,
    );
    expect(zonesResponse.ok()).toBeTruthy();
    const zones = (await zonesResponse.json()) as DeliveryZone[];
    const minimumOrder = Number(zones[0]?.minimum_order_syp ?? 0);
    const purchasable = selectPurchasableProduct(products.results, minimumOrder);

    const customerContext = await createArabicContext(browser, customerUrl);
    contexts.push(customerContext);
    const customerPage = await customerContext.newPage();
    monitorRuntime(customerPage, runtimeFailures);
    await login(customerPage, customerPhone);

    await customerPage.goto(`/products/${purchasable.product.slug}`);
    await customerPage.getByRole('button', { name: 'أضف للسلة' }).click();
    for (let index = 1; index < purchasable.quantity; index += 1) {
      await customerPage.locator('.detail-quantity-control button').last().click();
    }
    await customerPage.goto('/cart');
    await customerPage.getByRole('link', { name: 'متابعة إلى العنوان' }).click();
    await expect(customerPage).toHaveURL(/\/checkout$/);
    await customerPage.getByLabel('ملاحظات الطلب').fill('طلب آلي للتحقق من دورة الطلب كاملة');
    await customerPage.getByRole('button', { name: 'تأكيد وإرسال الطلب' }).click();

    const success = customerPage.getByTestId('checkout-success');
    await expect(success).toBeVisible();
    const orderNumber = (await success.locator('strong[dir="ltr"]').first().innerText()).trim();
    const trackingLink = success.getByRole('link', { name: 'متابعة الطلب' });
    const trackingPath = await trackingLink.getAttribute('href');
    expect(orderNumber).toMatch(/^ORD-\d{8}$/);
    expect(trackingPath).toMatch(/^\/account\/orders\//);

    const adminContext = await createArabicContext(browser, adminUrl);
    contexts.push(adminContext);
    const adminPage = await adminContext.newPage();
    monitorRuntime(adminPage, runtimeFailures);
    await login(adminPage, adminPhone);
    await adminPage.goto('/orders');
    await adminPage.getByPlaceholder('ابحث برقم الطلب أو اسم الزبون أو الهاتف').fill(orderNumber);

    const orderCard = adminPage.locator(
      `[data-testid="admin-order-card"][data-order-number="${orderNumber}"]`,
    );
    await expect(orderCard).toBeVisible();
    await orderCard.getByRole('button', { name: 'قبول الطلب' }).click();
    await adminPage.getByRole('dialog').getByRole('button', { name: 'تأكيد القبول' }).click();
    await expect(orderCard).toContainText('مقبول');

    await orderCard.getByRole('button', { name: 'بدء التجهيز' }).click();
    const pickingDialog = adminPage.getByRole('dialog');
    await expect(pickingDialog).toContainText(orderNumber);
    await pickingDialog.getByRole('button', { name: 'حفظ المراجعة' }).click();
    const markReadyButton = pickingDialog.getByRole('button', {
      name: 'اعتماد الجاهزية وإصدار الفاتورة',
    });
    await expect(markReadyButton).toBeEnabled();
    await markReadyButton.click();
    await expect(pickingDialog).toContainText('هذا الطلب جاهز وقد أُصدرت فاتورته.');
    await pickingDialog.getByRole('button', { name: 'إغلاق' }).click();

    await adminPage.goto('/delivery');
    const readyOrder = adminPage.locator(
      `[data-testid="ready-delivery-order"][data-order-number="${orderNumber}"]`,
    );
    await expect(readyOrder).toBeVisible();
    await readyOrder.getByRole('button', { name: 'تعيين السائق' }).click();
    const assignDialog = adminPage.getByRole('dialog');
    await assignDialog.getByRole('combobox', { name: 'السائق' }).click();
    await adminPage.getByRole('option', { name: /سائق اختبار E2E/ }).click();
    await assignDialog.getByRole('button', { name: 'تأكيد الإسناد' }).click();
    await expect(
      adminPage.locator(`[data-testid="delivery-assignment"][data-order-number="${orderNumber}"]`),
    ).toBeVisible();

    const driverContext = await createArabicContext(browser, adminUrl);
    contexts.push(driverContext);
    const driverPage = await driverContext.newPage();
    monitorRuntime(driverPage, runtimeFailures);
    await login(driverPage, driverPhone);
    await driverPage.goto('/delivery');
    const driverAssignment = driverPage.locator(
      `[data-testid="my-delivery-assignment"][data-order-number="${orderNumber}"]`,
    );
    await expect(driverAssignment).toBeVisible();
    await driverAssignment.getByRole('button', { name: 'بدء التوصيل' }).click();
    await expect(driverAssignment).toContainText('خرج للتوصيل');
    await driverAssignment.getByRole('button', { name: 'تم التسليم' }).click();
    const completeDialog = driverPage.getByRole('dialog');
    await completeDialog.getByRole('button', { name: 'تأكيد التسليم' }).click();
    await expect(driverAssignment).toContainText('تم التسليم');
    await expect(driverAssignment).toContainText('المبلغ المحصل');

    expect(trackingPath).not.toBeNull();
    await customerPage.goto(trackingPath!);
    await expect(customerPage.locator('.order-status--delivered')).toContainText('تم التسليم');
    await expect(customerPage.getByText(orderNumber, { exact: true })).toBeVisible();

    expect(runtimeFailures).toEqual([]);
  } finally {
    await Promise.allSettled(contexts.map((context) => context.close()));
  }
});

function selectPurchasableProduct(products: StorefrontProduct[], minimumOrder: number) {
  for (const product of products) {
    const variant = product.variants.find((item) => item.is_default) ?? product.variants[0];
    if (!variant) continue;
    const price = Number(variant.offer_price_syp ?? variant.sale_price_syp ?? 0);
    const available = Number(variant.available_quantity);
    if (price <= 0 || available <= 0) continue;
    const quantity = Math.max(1, Math.ceil(minimumOrder / price));
    if (quantity <= available) return { product, quantity };
  }
  throw new Error('No storefront product can satisfy the delivery-zone minimum order.');
}

async function createArabicContext(browser: Browser, baseURL: string): Promise<BrowserContext> {
  const context = await browser.newContext({ baseURL, locale: 'ar-SY' });
  await context.addInitScript(() => {
    if (window.location.protocol === 'about:') return;
    if (!sessionStorage.getItem('royalmarket-e2e-initialized')) {
      localStorage.clear();
      sessionStorage.setItem('royalmarket-e2e-initialized', 'true');
    }
    localStorage.setItem('royalmarket-language', 'ar');
    localStorage.setItem('royalmarket-customer-language', 'ar');
  });
  return context;
}

async function login(page: Page, phoneNumber: string): Promise<void> {
  await page.goto('/login');
  await page.getByLabel('رقم الهاتف').fill(phoneNumber);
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
