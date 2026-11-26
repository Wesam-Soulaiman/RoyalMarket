import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { ProductImagesEditor } from '@/features/catalog/products/ProductImagesEditor';

const apiMocks = vi.hoisted(() => ({
  deleteProductImage: vi.fn(),
  getProductImages: vi.fn().mockResolvedValue([]),
  reorderProductImages: vi.fn(),
  uploadProductImage: vi.fn().mockResolvedValue({ id: 'uploaded-image' }),
}));

vi.mock('@royalmarket/api-client', () => ({
  catalogApi: apiMocks,
  normalizeApiError: () => ({ message: '' }),
}));

vi.mock('react-i18next', () => ({
  useTranslation: () => ({
    i18n: { resolvedLanguage: 'en' },
    t: (key: string) => key,
  }),
}));

vi.mock('react-toastify', () => ({
  toast: { error: vi.fn(), success: vi.fn() },
}));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

describe('ProductImagesEditor', () => {
  it('uploads a supported image when it is dropped on the upload area', async () => {
    const queryClient = new QueryClient({
      defaultOptions: { mutations: { retry: false }, queries: { retry: false } },
    });
    const product = {
      id: 'product-1',
      images: [],
      name_ar: 'منتج تجريبي',
      name_en: 'Sample product',
    };
    render(
      <QueryClientProvider client={queryClient}>
        <ProductImagesEditor organizationId="organization-1" product={product as never} />
      </QueryClientProvider>,
    );

    const file = new File(['image-content'], 'front.webp', { type: 'image/webp' });
    const dropzone = screen.getByRole('button', { name: 'images.dropzoneAria' });
    fireEvent.drop(dropzone, {
      dataTransfer: {
        files: [file],
        items: [
          {
            getAsFile: () => file,
            kind: 'file',
            type: file.type,
          },
        ],
        types: ['Files'],
      },
    });

    await waitFor(() => {
      expect(apiMocks.uploadProductImage).toHaveBeenCalledWith(
        'organization-1',
        'product-1',
        file,
        'منتج تجريبي',
        'Sample product',
      );
    });
  });
});
