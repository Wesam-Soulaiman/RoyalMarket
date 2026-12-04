import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import POSManagementPage from '@/features/pos/POSManagementPage';

const mocks = vi.hoisted(() => ({
  getAdminReport: vi.fn(),
  downloadAdminReport: vi.fn(),
  permissions: ['pos.view', 'pos.manage_registers', 'pos.sell', 'reports.view_sales'],
}));

vi.mock('@royalmarket/api-client', () => ({
  posApi: {
    getAdminReport: mocks.getAdminReport,
    downloadAdminReport: mocks.downloadAdminReport,
    getAdminRegisters: vi.fn(),
    getAdminShifts: vi.fn(),
    getAdminSales: vi.fn(),
  },
  normalizeApiError: () => ({ message: 'request failed' }),
}));

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string) => key,
    i18n: { resolvedLanguage: 'en' },
  }),
}));

vi.mock('@/features/auth/useAuth', () => ({
  useCurrentUser: () => ({
    data: {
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
    date_to: '2026-12-03',
    timezone: 'Asia/Damascus',
  },
  totals: {
    register_count: 2,
    active_register_count: 1,
    open_shift_count: 1,
    closed_shift_count: 3,
    sale_count: 4,
    gross_sales_syp: '120000.00',
    discounts_syp: '5000.00',
    refunds_syp: '10000.00',
    net_sales_syp: '110000.00',
    average_sale_syp: '30000.00',
    cash_difference_syp: '-1000.00',
  },
  by_register: [
    {
      register_id: 'register-1',
      code: 'POS-01',
      name_ar: 'الكاشير الرئيسي',
      name_en: 'Main register',
      sale_count: 4,
      gross_sales_syp: '120000.00',
      refunds_syp: '10000.00',
      net_sales_syp: '110000.00',
    },
  ],
  generated_at: '2026-12-03T10:00:00+03:00',
};

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('POSManagementPage', () => {
  it('loads the POS report and renders register performance', async () => {
    mocks.getAdminReport.mockResolvedValue(report);
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <POSManagementPage />
      </QueryClientProvider>,
    );

    await waitFor(() => {
      expect(mocks.getAdminReport).toHaveBeenCalledWith('organization-1', { period: 'month' });
    });
    expect(await screen.findByText('POS-01')).toBeInTheDocument();
    expect(screen.getAllByText(/110,000 currency/).length).toBeGreaterThan(0);
    expect(screen.getByText('tabs.registers')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'export.excel' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'export.pdf' })).toBeInTheDocument();
  });
});
