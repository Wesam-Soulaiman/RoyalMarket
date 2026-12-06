import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test';

const adminUrl = process.env.E2E_ADMIN_URL ?? 'http://localhost:5173';
const password = process.env.E2E_PASSWORD ?? 'RoyalMarket-E2E#2026';
const adminPhone = '+963944000902';

test('order realtime connection stays open across Redis receive windows', async ({ browser }) => {
  const context = await englishContext(browser);
  const closedOrderSockets: string[] = [];
  let monitorConnectionCloses = false;

  try {
    const page = await context.newPage();
    page.on('websocket', (socket) => {
      if (!socket.url().includes('/ws/organizations/')) return;
      socket.on('close', () => {
        if (monitorConnectionCloses) closedOrderSockets.push(socket.url());
      });
    });

    await login(page);

    const status = page.getByTestId('order-realtime-status');
    await expect(status).toHaveText('Live updates');
    await page.waitForTimeout(1_000);
    monitorConnectionCloses = true;

    await page.waitForTimeout(16_000);

    await expect(status).toHaveText('Live updates');
    expect(closedOrderSockets).toEqual([]);
  } finally {
    await context.close();
  }
});

async function englishContext(browser: Browser): Promise<BrowserContext> {
  const context = await browser.newContext({ baseURL: adminUrl, locale: 'en-US' });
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
