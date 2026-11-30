import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import ProductSpreadsheetDialog from '@/features/catalog/products/ProductSpreadsheetDialog';

const apiMocks = vi.hoisted(() => ({
  applyProductBulkUpdate: vi.fn(),
  applyProductImport: vi.fn(),
  downloadProductBulkUpdateWorkbook: vi.fn(),
  downloadProductImportTemplate: vi.fn(),
  previewProductBulkUpdate: vi.fn(),
  previewProductImport: vi.fn(),
}));

vi.mock('@royalmarket/api-client', () => ({
  catalogApi: apiMocks,
  normalizeApiError: () => ({ message: '' }),
}));

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    t: (key: string) => key,
  }),
}));

vi.mock('react-toastify', () => ({
  toast: { error: vi.fn(), success: vi.fn(), warning: vi.fn() },
}));

const previewResult = {
  summary: {
    total_rows: 1,
    changed_rows: 1,
    unchanged_rows: 0,
    error_rows: 0,
    price_changes: 1,
    stock_changes: 1,
    applied_rows: 0,
  },
  rows: [
    {
      row_number: 2,
      status: 'changed' as const,
      identifier: 'variant-1',
      product_name: 'Dish soap',
      variant_name: 'One liter',
      warehouse_code: 'MAIN-WH',
      changes: [{ field: 'sale_price', before: '2.00', after: '2.50' }],
      errors: [],
    },
  ],
};

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('ProductSpreadsheetDialog', () => {
  it('previews and applies a validated bulk update with its audit reason', async () => {
    apiMocks.previewProductBulkUpdate.mockResolvedValue(previewResult);
    apiMocks.applyProductBulkUpdate.mockResolvedValue({
      ...previewResult,
      summary: { ...previewResult.summary, applied_rows: 1 },
    });
    const queryClient = new QueryClient({
      defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
    });
    render(
      <QueryClientProvider client={queryClient}>
        <ProductSpreadsheetDialog
          organizationId="organization-1"
          canBulkUpdate
          canImport
          onClose={vi.fn()}
        />
      </QueryClientProvider>,
    );

    const file = new File(['spreadsheet'], 'bulk.xlsx', {
      type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    });
    fireEvent.drop(screen.getByRole('button', { name: 'excel.dropTitle' }), {
      dataTransfer: {
        files: [file],
        items: [{ getAsFile: () => file, kind: 'file', type: file.type }],
        types: ['Files'],
      },
    });

    await waitFor(() => {
      expect(screen.getByText('bulk.xlsx')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('excel.reason'), {
      target: { value: 'Supplier price list' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'excel.preview' }));

    await waitFor(() => {
      expect(apiMocks.previewProductBulkUpdate).toHaveBeenCalledWith('organization-1', file);
      expect(screen.getByText('Dish soap')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'excel.apply' }));
    await waitFor(() => {
      expect(apiMocks.applyProductBulkUpdate).toHaveBeenCalledWith(
        'organization-1',
        file,
        'Supplier price list',
      );
      expect(screen.getByText('excel.appliedNotice')).toBeInTheDocument();
    });
  });
});
