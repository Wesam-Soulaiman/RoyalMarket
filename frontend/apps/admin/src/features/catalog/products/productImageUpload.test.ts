import type { Product, ProductImage } from '@royalmarket/api-client';
import { describe, expect, it, vi } from 'vitest';

import { uploadPendingProductImages } from '@/features/catalog/products/productImageUpload';

describe('uploadPendingProductImages', () => {
  it('uploads files in order and keeps failed files available for retry', async () => {
    const first = new File(['first'], 'front.webp', { type: 'image/webp' });
    const second = new File(['second'], 'back.webp', { type: 'image/webp' });
    const uploadedImage = { id: 'image-1' } as ProductImage;
    const upload = vi
      .fn()
      .mockResolvedValueOnce(uploadedImage)
      .mockRejectedValueOnce(new Error('network error'));
    const product = {
      id: 'product-1',
      name_ar: 'منتج',
      name_en: 'Product',
      images: [],
    } as unknown as Product;

    const result = await uploadPendingProductImages(
      'organization-1',
      product,
      [first, second],
      upload,
    );

    expect(upload).toHaveBeenNthCalledWith(
      1,
      'organization-1',
      'product-1',
      first,
      'منتج',
      'Product',
    );
    expect(upload).toHaveBeenNthCalledWith(
      2,
      'organization-1',
      'product-1',
      second,
      'منتج',
      'Product',
    );
    expect(result.uploadedCount).toBe(1);
    expect(result.failedFiles).toEqual([second]);
    expect(result.product.images).toEqual([uploadedImage]);
  });
});
