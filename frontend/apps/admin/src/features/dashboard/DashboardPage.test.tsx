import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import DashboardPage from '@/features/dashboard/DashboardPage';

const mocks = vi.hoisted(() => ({
  getDashboard: vi.fn(),
  permissions: ['reports.view_sales', 'reports.view_profit', 'orders.view'],
}));

vi.mock('@royalmarket/api-client', () => ({
  reportsApi: { getDashboard: mocks.getDashboard },
  normalizeApiError: () => ({ message: 'request failed' }),
}));

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string) => key,
    i18n: { resolvedLanguage: 'en' },
  }),
}));

vi.mock('react-router-dom', () => ({
  useNavigate: () => vi.fn(),
}));

vi.mock('@/features/auth/useAuth', () => ({
  useCurrentUser: () => ({
    data: {
      id: 'user-1',
      phone_number: '+963900000001',
      full_name: 'Store Owner',
      employee_memberships: [
        {
          employee_id: 'employee-1',
          employee_code: 'OWNER-001',
          organization: {
            id: 'organization-1',
            slug: 'royal-market',
            name_ar: 'رويال ماركت',
            name_en: 'Royal Market',
          },
          permission_codes: mocks.permissions,
        },
      ],
    },
  }),
}));

vi.mock('@/store/organizationStore', () => ({
  useOrganizationStore: (selector: (state: { selectedOrganizationId: string }) => unknown) =>
    selector({ selectedOrganizationId: 'organization-1' }),
  resolveMembership: (user: { employee_memberships: unknown[] }) => user.employee_memberships[0],
  hasPermission: (_membership: unknown, code: string) => mocks.permissions.includes(code),
}));

const report = {
  period: {
    preset: 'month',
    date_from: '2026-12-01',
    date_to: '2026-12-01',
    timezone: 'Asia/Damascus',
  },
  sales: {
    sales_syp: '30000.00',
    refunds_syp: '0.00',
    net_sales_syp: '30000.00',
    orders_created: 1,
    delivered_orders: 1,
    cancelled_orders: 0,
    rejected_orders: 0,
    active_orders: 0,
    average_order_value_syp: '30000.00',
    cash_collected_syp: '30000.00',
    cash_outstanding_syp: '0.00',
    estimated_profit_syp: '15000.00',
    profit_visible: true,
    profit_is_estimated: true,
  },
  inventory: {
    tracked_variants: 10,
    low_stock: 2,
    out_of_stock: 1,
    expiring_within_30_days: 1,
  },
  procurement: {
    purchases_usd: '25.0000',
    paid_usd: '20.0000',
    period_outstanding_usd: '5.0000',
    supplier_outstanding_usd: '7.5000',
  },
  returns: {
    return_count: 0,
    returned_quantity: '0.000',
    saleable_quantity: '0.000',
    damaged_quantity: '0.000',
    product_refunds_syp: '0.00',
    delivery_refunds_syp: '0.00',
    total_refunds_syp: '0.00',
  },
  marketing: {
    total_discount_syp: '3000.00',
    promotion_discount_syp: '2000.00',
    coupon_discount_syp: '1000.00',
    promotion_uses: 1,
    coupon_uses: 1,
  },
  daily_series: [
    {
      date: '2026-12-01',
      sales_syp: '30000.00',
      refunds_syp: '0.00',
      net_sales_syp: '30000.00',
      orders_created: 1,
      cash_collected_syp: '30000.00',
    },
  ],
  top_products: [
    {
      name_ar: 'عصير',
      name_en: 'Juice',
      quantity: '1.000',
      sales_syp: '30000.00',
    },
  ],
  top_categories: [
    {
      name_ar: 'مشروبات',
      name_en: 'Drinks',
      quantity: '1.000',
      sales_syp: '30000.00',
    },
  ],
  generated_at: '2026-12-01T10:00:00+03:00',
  cache_ttl_seconds: 60,
};

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  mocks.permissions.splice(
    0,
    mocks.permissions.length,
    'reports.view_sales',
    'reports.view_profit',
    'orders.view',
  );
});

describe('DashboardPage', () => {
  it('loads and renders operational report data for an authorized employee', async () => {
    mocks.getDashboard.mockResolvedValue(report);
    renderDashboard();

    await waitFor(() => {
      expect(mocks.getDashboard).toHaveBeenCalledWith('organization-1', { period: 'month' });
    });
    expect(await screen.findByText('Juice')).toBeInTheDocument();
    expect(screen.getByText('Drinks')).toBeInTheDocument();
    expect(screen.getByText('profit.title')).toBeInTheDocument();
    expect(screen.getAllByText('30,000 currency.syp').length).toBeGreaterThan(0);
  });

  it('does not request financial data without the sales report permission', () => {
    mocks.permissions.splice(0, mocks.permissions.length, 'orders.view');
    renderDashboard();

    expect(screen.getByText('noReportPermission')).toBeInTheDocument();
    expect(mocks.getDashboard).not.toHaveBeenCalled();
  });
});

function renderDashboard() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={queryClient}>
      <DashboardPage />
    </QueryClientProvider>,
  );
}
