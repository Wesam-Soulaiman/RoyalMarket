import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test';

const adminUrl = process.env.E2E_ADMIN_URL ?? 'http://localhost:5173';
const password = process.env.E2E_PASSWORD ?? 'RoyalMarket-E2E#2026';
const adminPhone = '+963944000902';

test('date picker keeps the application root accessible on touch devices', async ({ browser }) => {
  const accessibilityWarnings: string[] = [];
  const context = await englishTouchContext(browser);

  try {
    const page = await context.newPage();
    page.on('console', (message) => {
      if (message.text().includes('Blocked aria-hidden')) {
        accessibilityWarnings.push(message.text());
      }
    });

    await login(page);
    await page.getByRole('button', { name: 'Custom' }).click();
    await page
      .getByLabel(/Choose date/i)
      .first()
      .click();

    await expect(page.getByRole('grid')).toBeVisible();
    await expect(page.locator('#root')).not.toHaveAttribute('aria-hidden', 'true');
    expect(accessibilityWarnings).toEqual([]);
  } finally {
    await context.close();
  }
});

async function englishTouchContext(browser: Browser): Promise<BrowserContext> {
  const context = await browser.newContext({
    baseURL: adminUrl,
    locale: 'en-US',
    viewport: { width: 390, height: 844 },
    hasTouch: true,
    isMobile: true,
  });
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
