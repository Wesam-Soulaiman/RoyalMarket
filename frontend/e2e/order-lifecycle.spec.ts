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
    name_ar: string;
    unit: string;
    sale_type: 'unit' | 'weight';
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

interface PreparedOrderSnapshot {
  final_subtotal_syp: string | null;
  final_total_syp: string | null;
  lines: Array<{
    variant_id: string;
    fulfilled_quantity: string | null;
    final_line_total_syp: string | null;
    is_removed: boolean;
  }>;
  invoice: {
    total_syp: string;
  } | null;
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
    const adminContext = await createArabicContext(browser, adminUrl);
    contexts.push(adminContext);
    const adminPage = await adminContext.newPage();
    monitorRuntime(adminPage, runtimeFailures);
    await login(adminPage, adminPhone);
    await adminPage.goto('/orders');
    await expect(adminPage.getByTestId('order-realtime-status')).toContainText('تحديث مباشر');

    await customerPage.getByRole('button', { name: 'تأكيد وإرسال الطلب' }).click();

    const success = customerPage.getByTestId('checkout-success');
    await expect(success).toBeVisible();
    const orderNumber = (await success.locator('strong[dir="ltr"]').first().innerText()).trim();
    const trackingLink = success.getByRole('link', { name: 'متابعة الطلب' });
    const trackingPath = await trackingLink.getAttribute('href');
    expect(orderNumber).toMatch(/^ORD-\d{8}$/);
    expect(trackingPath).toMatch(/^\/account\/orders\//);
    await expect(adminPage.getByText(`طلب جديد ${orderNumber}`, { exact: false })).toBeVisible();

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

test('picking records actual weight, removes an unavailable product, and recalculates the invoice', async ({
  browser,
  request,
}) => {
  const runtimeFailures: string[] = [];
  const contexts: BrowserContext[] = [];

  try {
    const {
      page: customerPage,
      weighted,
      removable,
    } = await prepareAdjustedOrderCheckout({
      browser,
      request,
      contexts,
      runtimeFailures,
    });
    const initialWeightedAvailability = Number(weighted.variant.available_quantity);
    const initialRemovableAvailability = Number(removable.variant.available_quantity);
    await customerPage.getByRole('button', { name: 'تأكيد وإرسال الطلب' }).click();

    const success = customerPage.getByTestId('checkout-success');
    await expect(success).toBeVisible();
    const orderNumber = (await success.locator('strong[dir="ltr"]').first().innerText()).trim();
    const trackingPath = await success
      .getByRole('link', { name: 'متابعة الطلب' })
      .getAttribute('href');
    expect(trackingPath).toMatch(/^\/account\/orders\//);

    const adminPage = await createAuthenticatedPage({
      browser,
      baseURL: adminUrl,
      phoneNumber: adminPhone,
      contexts,
      runtimeFailures,
    });
    const orderCard = await openAdminOrder(adminPage, orderNumber);
    await acceptOrder(adminPage, orderCard);
    await orderCard.getByRole('button', { name: 'بدء التجهيز' }).click();

    const pickingDialog = adminPage.getByRole('dialog');
    const weightedLine = pickingDialog.locator(
      `[data-testid="picking-line"][data-variant-id="${weighted.variant.id}"]`,
    );
    const removableLine = pickingDialog.locator(
      `[data-testid="picking-line"][data-variant-id="${removable.variant.id}"]`,
    );
    await expect(weightedLine).toContainText(weighted.product.name_ar);
    await expect(removableLine).toContainText(removable.product.name_ar);

    const actualWeight = weighted.quantity - 0.5;
    await weightedLine.getByLabel('الكمية / الوزن الفعلي').fill(actualWeight.toFixed(3));
    await weightedLine.getByLabel('سبب التعديل').fill('الوزن الفعلي بعد التجهيز');
    await removableLine.getByLabel('الكمية / الوزن الفعلي').fill('0');
    await removableLine.getByLabel('سبب التعديل').fill('غير متوفر أثناء التجهيز');
    await pickingDialog.getByRole('button', { name: 'حفظ المراجعة' }).click();

    const readyButton = pickingDialog.getByRole('button', {
      name: 'اعتماد الجاهزية وإصدار الفاتورة',
    });
    await expect(readyButton).toBeEnabled();
    await readyButton.click();
    await expect(pickingDialog).toContainText('هذا الطلب جاهز وقد أُصدرت فاتورته.');

    expect(trackingPath).not.toBeNull();
    await customerPage.goto(trackingPath!);
    const weightedArticle = customerPage
      .locator('.order-detail-products__list article')
      .filter({ hasText: weighted.product.name_ar });
    const removedArticle = customerPage
      .locator('.order-detail-products__list article')
      .filter({ hasText: removable.product.name_ar });
    await expect(weightedArticle).toContainText(`${actualWeight}×`);
    await expect(weightedArticle).toContainText('تم تعديل الكمية المطلوبة');
    await expect(weightedArticle).toContainText('الوزن الفعلي بعد التجهيز');
    await expect(removedArticle).toHaveClass(/removed/);
    await expect(removedArticle).toContainText('لم يتوفر المنتج وحُذف أثناء التجهيز');
    await expect(removedArticle).toContainText('غير متوفر أثناء التجهيز');
    await expect(customerPage.getByText(/^INV-\d{8}$/)).toBeVisible();

    const preparedOrder = await loadCustomerOrder(customerPage, trackingPath!);
    const preparedWeighted = preparedOrder.lines.find(
      (line) => line.variant_id === weighted.variant.id,
    );
    const preparedRemoved = preparedOrder.lines.find(
      (line) => line.variant_id === removable.variant.id,
    );
    expect(preparedWeighted?.fulfilled_quantity).toBe(actualWeight.toFixed(3));
    expect(preparedWeighted?.is_removed).toBe(false);
    expect(preparedRemoved?.fulfilled_quantity).toBe('0.000');
    expect(preparedRemoved?.is_removed).toBe(true);
    expect(preparedRemoved?.final_line_total_syp).toBe('0.00');
    expect(preparedOrder.final_subtotal_syp).toBe(preparedWeighted?.final_line_total_syp);
    expect(preparedOrder.invoice?.total_syp).toBe(preparedOrder.final_total_syp);

    await expectVariantAvailability(request, weighted, initialWeightedAvailability - actualWeight);
    await expectVariantAvailability(request, removable, initialRemovableAvailability);
    expect(runtimeFailures).toEqual([]);
  } finally {
    await Promise.allSettled(contexts.map((context) => context.close()));
  }
});

test('cancelling a new order releases its reservation and informs the customer', async ({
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
      note: 'اختبار إلغاء الطلب وتحرير المخزون',
    });
    const initialAvailability = Number(candidate.variant.available_quantity);
    await customerPage.getByRole('button', { name: 'تأكيد وإرسال الطلب' }).click();

    const success = customerPage.getByTestId('checkout-success');
    await expect(success).toBeVisible();
    const orderNumber = (await success.locator('strong[dir="ltr"]').first().innerText()).trim();
    const trackingPath = await success
      .getByRole('link', { name: 'متابعة الطلب' })
      .getAttribute('href');

    const adminPage = await createAuthenticatedPage({
      browser,
      baseURL: adminUrl,
      phoneNumber: adminPhone,
      contexts,
      runtimeFailures,
    });
    const orderCard = await openAdminOrder(adminPage, orderNumber);
    await orderCard.getByRole('button', { name: 'إلغاء الطلب' }).click();
    const cancelDialog = adminPage.getByRole('dialog');
    await cancelDialog.getByLabel('السبب').fill('طلب الزبون إلغاء الطلب');
    await cancelDialog.getByRole('button', { name: 'تأكيد الإلغاء' }).click();
    await expect(orderCard).toContainText('ملغى');
    await expectVariantAvailability(request, candidate, initialAvailability);

    expect(trackingPath).not.toBeNull();
    await customerPage.goto(trackingPath!);
    await expect(customerPage.locator('.order-status--cancelled')).toContainText('ملغى');
    await expect(
      customerPage.getByRole('alert').getByText('طلب الزبون إلغاء الطلب', { exact: true }),
    ).toBeVisible();
    expect(runtimeFailures).toEqual([]);
  } finally {
    await Promise.allSettled(contexts.map((context) => context.close()));
  }
});

test('driver reports a failed delivery and the customer sees the reason', async ({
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
      note: 'اختبار تعذر التوصيل',
    });
    await customerPage.getByRole('button', { name: 'تأكيد وإرسال الطلب' }).click();
    const success = customerPage.getByTestId('checkout-success');
    await expect(success).toBeVisible();
    const orderNumber = (await success.locator('strong[dir="ltr"]').first().innerText()).trim();
    const trackingPath = await success
      .getByRole('link', { name: 'متابعة الطلب' })
      .getAttribute('href');

    const adminPage = await createAuthenticatedPage({
      browser,
      baseURL: adminUrl,
      phoneNumber: adminPhone,
      contexts,
      runtimeFailures,
    });
    const orderCard = await openAdminOrder(adminPage, orderNumber);
    await acceptOrder(adminPage, orderCard);
    await reviewAndMarkReady(adminPage, orderCard);
    await assignOrderToE2EDriver(adminPage, orderNumber);

    const driverPage = await createAuthenticatedPage({
      browser,
      baseURL: adminUrl,
      phoneNumber: driverPhone,
      contexts,
      runtimeFailures,
    });
    await driverPage.goto('/delivery');
    const assignment = driverPage.locator(
      `[data-testid="my-delivery-assignment"][data-order-number="${orderNumber}"]`,
    );
    await expect(assignment).toBeVisible();
    await assignment.getByRole('button', { name: 'بدء التوصيل' }).click();
    await expect(assignment).toContainText('خرج للتوصيل');
    await assignment.getByRole('button', { name: 'تعذر التوصيل' }).click();
    const failDialog = driverPage.getByRole('dialog');
    await failDialog.getByLabel('سبب تعذر التوصيل').fill('تعذر الوصول إلى عنوان الزبون');
    await failDialog.getByRole('button', { name: 'تسجيل التعذر' }).click();
    await expect(assignment).toContainText('تعذر التوصيل');
    await expect(assignment).toContainText('تعذر الوصول إلى عنوان الزبون');

    expect(trackingPath).not.toBeNull();
    await customerPage.goto(trackingPath!);
    await expect(customerPage.locator('.order-status--delivery_failed')).toContainText(
      'تعذر التوصيل',
    );
    await expect(
      customerPage.getByRole('alert').getByText('تعذر الوصول إلى عنوان الزبون', { exact: true }),
    ).toBeVisible();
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
  await addCandidateToCart(page, candidate);
  await page.goto('/cart');
  await page.getByRole('link', { name: 'متابعة إلى العنوان' }).click();
  await expect(page).toHaveURL(/\/checkout$/);
  await page.getByLabel('ملاحظات الطلب').fill(note);
  return { page, candidate };
}

async function loadCheckoutCandidate(request: APIRequestContext): Promise<CheckoutCandidate> {
  const { products, minimumOrder } = await loadCheckoutCatalog(request);
  return selectPurchasableProduct(products, minimumOrder);
}

async function prepareAdjustedOrderCheckout({
  browser,
  request,
  contexts,
  runtimeFailures,
}: {
  browser: Browser;
  request: APIRequestContext;
  contexts: BrowserContext[];
  runtimeFailures: string[];
}): Promise<{ page: Page; weighted: CheckoutCandidate; removable: CheckoutCandidate }> {
  const { products, minimumOrder } = await loadCheckoutCatalog(request);
  const weighted = selectWeightedProduct(products, minimumOrder);
  const removable = selectRemovableProduct(products, weighted.variant.id);
  const page = await createAuthenticatedPage({
    browser,
    baseURL: customerUrl,
    phoneNumber: customerPhone,
    contexts,
    runtimeFailures,
  });
  await addCandidateToCart(page, weighted);
  await addCandidateToCart(page, removable);
  await page.goto('/cart');
  await page.getByRole('link', { name: 'متابعة إلى العنوان' }).click();
  await expect(page).toHaveURL(/\/checkout$/);
  await page.getByLabel('ملاحظات الطلب').fill('اختبار الوزن الفعلي وحذف منتج أثناء التجهيز');
  return { page, weighted, removable };
}

async function loadCheckoutCatalog(
  request: APIRequestContext,
): Promise<{ products: StorefrontProduct[]; minimumOrder: number }> {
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
  return {
    products: products.results,
    minimumOrder: Number(zones[0]?.minimum_order_syp ?? 0),
  };
}

async function addCandidateToCart(page: Page, candidate: CheckoutCandidate): Promise<void> {
  await page.goto(`/products/${candidate.product.slug}`);
  await page.getByRole('button', { name: 'أضف للسلة' }).click();
  for (let index = 1; index < candidate.quantity; index += 1) {
    await page.locator('.detail-quantity-control button').last().click();
  }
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
  const orderCard = await openAdminOrder(page, orderNumber);
  await orderCard.getByRole('button', { name: 'رفض الطلب' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('السبب').fill(reason);
  await dialog.getByRole('button', { name: 'تأكيد الرفض' }).click();
  await expect(orderCard).toContainText('مرفوض');
}

async function openAdminOrder(page: Page, orderNumber: string) {
  await page.goto('/orders');
  await page.getByPlaceholder('ابحث برقم الطلب أو اسم الزبون أو الهاتف').fill(orderNumber);
  const orderCard = page.locator(
    `[data-testid="admin-order-card"][data-order-number="${orderNumber}"]`,
  );
  await expect(orderCard).toBeVisible();
  return orderCard;
}

async function acceptOrder(page: Page, orderCard: ReturnType<Page['locator']>): Promise<void> {
  await orderCard.getByRole('button', { name: 'قبول الطلب' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'تأكيد القبول' }).click();
  await expect(orderCard).toContainText('مقبول');
}

async function reviewAndMarkReady(
  page: Page,
  orderCard: ReturnType<Page['locator']>,
): Promise<void> {
  await orderCard.getByRole('button', { name: 'بدء التجهيز' }).click();
  const pickingDialog = page.getByRole('dialog');
  await pickingDialog.getByRole('button', { name: 'حفظ المراجعة' }).click();
  const readyButton = pickingDialog.getByRole('button', {
    name: 'اعتماد الجاهزية وإصدار الفاتورة',
  });
  await expect(readyButton).toBeEnabled();
  await readyButton.click();
  await expect(pickingDialog).toContainText('هذا الطلب جاهز وقد أُصدرت فاتورته.');
  await pickingDialog.getByRole('button', { name: 'إغلاق' }).click();
}

async function assignOrderToE2EDriver(page: Page, orderNumber: string): Promise<void> {
  await page.goto('/delivery');
  const readyOrder = page.locator(
    `[data-testid="ready-delivery-order"][data-order-number="${orderNumber}"]`,
  );
  await expect(readyOrder).toBeVisible();
  await readyOrder.getByRole('button', { name: 'تعيين السائق' }).click();
  const assignDialog = page.getByRole('dialog');
  await assignDialog.getByRole('combobox', { name: 'السائق' }).click();
  await page.getByRole('option', { name: /سائق اختبار E2E/ }).click();
  await assignDialog.getByRole('button', { name: 'تأكيد الإسناد' }).click();
  await expect(
    page.locator(`[data-testid="delivery-assignment"][data-order-number="${orderNumber}"]`),
  ).toBeVisible();
}

async function loadCustomerOrder(page: Page, trackingPath: string): Promise<PreparedOrderSnapshot> {
  const orderId = trackingPath.split('/').filter(Boolean).at(-1);
  if (!orderId) throw new Error(`Could not extract order id from ${trackingPath}`);
  return page.evaluate(async (evaluatedOrderId) => {
    const response = await fetch(`/api/v1/storefront/royal-market/orders/${evaluatedOrderId}/`, {
      credentials: 'include',
    });
    if (!response.ok) throw new Error(`Could not load prepared order: ${response.status}`);
    return (await response.json()) as PreparedOrderSnapshot;
  }, orderId);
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

function selectPurchasableProduct(
  products: StorefrontProduct[],
  minimumOrder: number,
): CheckoutCandidate {
  for (const product of products) {
    const variant = product.variants.find((item) => item.is_default) ?? product.variants[0];
    if (!variant) continue;
    const price = variantPrice(variant);
    const available = Number(variant.available_quantity);
    if (price <= 0 || available <= 0) continue;
    const quantity = Math.max(1, Math.ceil(minimumOrder / price));
    if (quantity <= available) return { product, variant, quantity };
  }
  throw new Error('No storefront product can satisfy the delivery-zone minimum order.');
}

function selectWeightedProduct(
  products: StorefrontProduct[],
  minimumOrder: number,
): CheckoutCandidate {
  for (const product of products) {
    const variant = product.variants.find((item) => item.is_default && item.sale_type === 'weight');
    if (!variant) continue;
    const price = variantPrice(variant);
    const available = Number(variant.available_quantity);
    const quantity = Math.max(2, Math.ceil(minimumOrder / price));
    if (price > 0 && quantity <= available) return { product, variant, quantity };
  }
  throw new Error('No weighted storefront product can satisfy the delivery-zone minimum order.');
}

function selectRemovableProduct(
  products: StorefrontProduct[],
  excludedVariantId: string,
): CheckoutCandidate {
  for (const product of products) {
    const variant = product.variants.find(
      (item) =>
        item.is_default &&
        item.sale_type === 'unit' &&
        item.id !== excludedVariantId &&
        variantPrice(item) > 0 &&
        Number(item.available_quantity) >= 1,
    );
    if (variant) return { product, variant, quantity: 1 };
  }
  throw new Error('No fixed-unit storefront product is available for removal testing.');
}

function variantPrice(variant: StorefrontProduct['variants'][number]): number {
  return Number(variant.offer_price_syp ?? variant.sale_price_syp ?? 0);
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
  page.on('console', (message) => {
    if (
      message.type() === 'error' &&
      /WebSocket.*closed before the connection is established/i.test(message.text())
    ) {
      failures.push(`console: ${message.text()}`);
    }
  });
  page.on('response', (response) => {
    if (response.status() >= 500 && response.url().startsWith('http://localhost:')) {
      failures.push(`${response.status()} ${response.request().method()} ${response.url()}`);
    }
  });
}
