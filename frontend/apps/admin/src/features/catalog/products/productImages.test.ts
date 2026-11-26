import type { ProductImage } from '@royalmarket/api-client';
import { describe, expect, it } from 'vitest';

import {
  maxProductImageBytes,
  moveProductImage,
  productImageFileError,
} from '@/features/catalog/products/productImages';

const image = (id: string): ProductImage => ({
  id,
  alt_text_ar: '',
  alt_text_en: '',
  mime_type: 'image/png',
  file_size: 1,
  original_width: 1,
  original_height: 1,
  thumbnail_url: null,
  thumbnail_width: 0,
  thumbnail_height: 0,
  card_url: null,
  card_width: 0,
  card_height: 0,
  detail_url: null,
  detail_width: 0,
  detail_height: 0,
  sort_order: 0,
  is_primary: false,
  status: 'pending',
  processing_error: '',
  created_at: '',
  updated_at: '',
});

describe('moveProductImage', () => {
  it('moves an image while preserving the others', () => {
    expect(
      moveProductImage([image('1'), image('2'), image('3')], 2, 0).map(({ id }) => id),
    ).toEqual(['3', '1', '2']);
  });

  it('returns the original array for an invalid move', () => {
    const images = [image('1')];
    expect(moveProductImage(images, 0, 2)).toBe(images);
  });
});

describe('productImageFileError', () => {
  it('accepts JPEG, PNG, and WebP files within the size limit', () => {
    expect(productImageFileError([new File(['image'], 'front.webp', { type: 'image/webp' })])).toBe(
      null,
    );
  });

  it('rejects unsupported file types and oversized images', () => {
    expect(productImageFileError([new File(['image'], 'front.gif', { type: 'image/gif' })])).toBe(
      'invalidType',
    );
    const oversized = new File(['image'], 'large.png', { type: 'image/png' });
    Object.defineProperty(oversized, 'size', { value: maxProductImageBytes + 1 });
    expect(productImageFileError([oversized])).toBe('tooLarge');
  });
});
