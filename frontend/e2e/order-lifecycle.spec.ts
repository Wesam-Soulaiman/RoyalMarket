import {
  expect,
  test,
  type APIRequestContext,
  type Browser,
  type BrowserContext,
  type Page,
} from '@playwright/test';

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
    id: string;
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

interface CheckoutCandidate {
  product: StorefrontProduct;
  variant: StorefrontProduct['variants'][number];
  quantity: number;
}

test('customer order reaches delivery and collection through the real UI', async ({
  browser,
  request,
}) => {
  const runtimeFailures: string[] = [];
  const contexts: BrowserContext[] = [];

  try {
    const { page: customerPage } = await prepareCustomerCheckout({
      browser,
      request,
      contexts,
      runtimeFailures,
      note: 'طلب آلي للتحقق من دورة الطلب كاملة',
    });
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

test('rapid repeated checkout activation creates one order and one reservation', async ({
  browser,
  request,
}) => {
  const runtimeFailures: string[] = [];
  const contexts: BrowserContext[] = [];

  try {
    const { page: customerPage, candidate } = await prepareCustomerCheckout({
      browser,
      request,
      contexts,
      runtimeFailures,
      note: 'اختبار منع تكرار الطلب',
    });
    let orderRequestCount = 0;
    customerPage.on('request', (outgoingRequest) => {
      if (
        outgoingRequest.method() === 'POST' &&
        outgoingRequest.url().endsWith('/api/v1/storefront/royal-market/orders/')
      ) {
        orderRequestCount += 1;
      }
    });

    const confirmButton = customerPage.getByRole('button', { name: 'تأكيد وإرسال الطلب' });
    await confirmButton.evaluate((button: HTMLButtonElement) => {
      button.click();
      button.click();
    });

    const success = customerPage.getByTestId('checkout-success');
    await expect(success).toBeVisible();
    const orderNumber = (await success.locator('strong[dir="ltr"]').first().innerText()).trim();
    expect(orderRequestCount).toBeGreaterThanOrEqual(1);

    await customerPage.goto('/account/orders');
    await expect(customerPage.getByText(orderNumber, { exact: true })).toHaveCount(1);

    const adminPage = await createAuthenticatedPage({
      browser,
      baseURL: adminUrl,
      phoneNumber: adminPhone,
      contexts,
      runtimeFailures,
    });
    await rejectOrder(adminPage, orderNumber, 'تنظيف حجز اختبار الضغط المكرر');
    await expectVariantAvailability(
      request,
      candidate,
      Number(candidate.variant.available_quantity),
    );
    expect(runtimeFailures).toEqual([]);
  } finally {
    await Promise.allSettled(contexts.map((context) => context.close()));
  }
});

test('checkout reports changed products when stock is reserved by another order', async ({
  browser,
  request,
}) => {
  const runtimeFailures: string[] = [];
  const contexts: BrowserContext[] = [];

  try {
    const { page: customerPage, candidate } = await prepareCustomerCheckout({
      browser,
      request,
      contexts,
      runtimeFailures,
      note: 'اختبار نفاد المخزون أثناء الدفع',
    });
    const competingOrder = await createCompetingOrder(
      customerPage,
      candidate.variant.id,
      candidate.variant.available_quantity,
    );
    expect(competingOrder.status).toBe(201);
    expect(competingOrder.orderNumber).toMatch(/^ORD-\d{8}$/);

    const adminPage = await createAuthenticatedPage({
      browser,
      baseURL: adminUrl,
      phoneNumber: adminPhone,
      contexts,
      runtimeFailures,
    });
    try {
      await customerPage.getByRole('button', { name: 'تأكيد وإرسال الطلب' }).click();
      await expect(
        customerPage.getByText('تغير توفر أحد المنتجات أو سعره. راجع السلة ثم حاول مجددًا.'),
      ).toBeVisible();
      await expect(customerPage.getByTestId('checkout-success')).toHaveCount(0);
    } finally {
      await rejectOrder(adminPage, competingOrder.orderNumber, 'تنظيف حجز اختبار نفاد المخزون');
    }
    await expectVariantAvailability(
      request,
      candidate,
      Number(candidate.variant.available_quantity),
    );
    expect(runtimeFailures).toEqual([]);
  } finally {
    await Promise.allSettled(contexts.map((context) => context.close()));
  }
});

async function prepareCustomerCheckout({
  browser,
  request,
  contexts,
  runtimeFailures,
  note,
}: {
  browser: Browser;
  request: APIRequestContext;
  contexts: BrowserContext[];
  runtimeFailures: string[];
  note: string;
}): Promise<{ page: Page; candidate: CheckoutCandidate }> {
  const candidate = await loadCheckoutCandidate(request);
  const page = await createAuthenticatedPage({
    browser,
    baseURL: customerUrl,
    phoneNumber: customerPhone,
    contexts,
    runtimeFailures,
  });
  await page.goto(`/products/${candidate.product.slug}`);
  await page.getByRole('button', { name: 'أضف للسلة' }).click();
  for (let index = 1; index < candidate.quantity; index += 1) {
    await page.locator('.detail-quantity-control button').last().click();
  }
  await page.goto('/cart');
  await page.getByRole('link', { name: 'متابعة إلى العنوان' }).click();
  await expect(page).toHaveURL(/\/checkout$/);
  await page.getByLabel('ملاحظات الطلب').fill(note);
  return { page, candidate };
}

async function loadCheckoutCandidate(request: APIRequestContext): Promise<CheckoutCandidate> {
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
  return selectPurchasableProduct(products.results, Number(zones[0]?.minimum_order_syp ?? 0));
}

async function createAuthenticatedPage({
  browser,
  baseURL,
  phoneNumber,
  contexts,
  runtimeFailures,
}: {
  browser: Browser;
  baseURL: string;
  phoneNumber: string;
  contexts: BrowserContext[];
  runtimeFailures: string[];
}): Promise<Page> {
  const context = await createArabicContext(browser, baseURL);
  contexts.push(context);
  const page = await context.newPage();
  monitorRuntime(page, runtimeFailures);
  await login(page, phoneNumber);
  return page;
}

async function rejectOrder(page: Page, orderNumber: string, reason: string): Promise<void> {
  await page.goto('/orders');
  await page.getByPlaceholder('ابحث برقم الطلب أو اسم الزبون أو الهاتف').fill(orderNumber);
  const orderCard = page.locator(
    `[data-testid="admin-order-card"][data-order-number="${orderNumber}"]`,
  );
  await expect(orderCard).toBeVisible();
  await orderCard.getByRole('button', { name: 'رفض الطلب' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('السبب').fill(reason);
  await dialog.getByRole('button', { name: 'تأكيد الرفض' }).click();
  await expect(orderCard).toContainText('مرفوض');
}

async function createCompetingOrder(
  page: Page,
  variantId: string,
  quantity: string,
): Promise<{ status: number; orderNumber: string }> {
  return page.evaluate(
    async ({ evaluatedVariantId, evaluatedQuantity }) => {
      const csrfResponse = await fetch('/api/v1/auth/csrf/', { credentials: 'include' });
      const csrfPayload = (await csrfResponse.json()) as { csrf_token: string };
      const response = await fetch('/api/v1/storefront/royal-market/orders/', {
        method: 'POST',
        credentials: 'include',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrfPayload.csrf_token,
        },
        body: JSON.stringify({
          idempotency_key: crypto.randomUUID(),
          notes: 'طلب منافس لحجز كامل مخزون اختبار E2E',
          lines: [{ variant_id: evaluatedVariantId, quantity: evaluatedQuantity }],
        }),
      });
      const payload = (await response.json()) as { order_number?: string };
      return { status: response.status, orderNumber: payload.order_number ?? '' };
    },
    { evaluatedVariantId: variantId, evaluatedQuantity: quantity },
  );
}

async function expectVariantAvailability(
  request: APIRequestContext,
  candidate: CheckoutCandidate,
  expected: number,
): Promise<void> {
  await expect
    .poll(async () => {
      const response = await request.get(
        `${customerUrl}/api/v1/storefront/royal-market/products/${candidate.product.slug}/`,
      );
      if (!response.ok()) return Number.NaN;
      const product = (await response.json()) as StorefrontProduct;
      return Number(
        product.variants.find((variant) => variant.id === candidate.variant.id)?.available_quantity,
      );
    })
    .toBe(expected);
}

function selectPurchasableProduct(products: StorefrontProduct[], minimumOrder: number) {
  for (const product of products) {
    const variant = product.variants.find((item) => item.is_default) ?? product.variants[0];
    if (!variant) continue;
    const price = Number(variant.offer_price_syp ?? variant.sale_price_syp ?? 0);
    const available = Number(variant.available_quantity);
    if (price <= 0 || available <= 0) continue;
    const quantity = Math.max(1, Math.ceil(minimumOrder / price));
    if (quantity <= available) return { product, variant, quantity };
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
