import { describe, expect, it } from 'vitest';

import { addProduct, localSubtotal, updateQuantity } from '@/cart';
import type { POSProduct } from '@royalmarket/api-client';

const product: POSProduct = {
  variant_id: 'variant-1',
  product_name_ar: 'مياه',
  product_name_en: 'Water',
  variant_name_ar: '1 لتر',
  variant_name_en: '1 litre',
  sku: 'WATER-1',
  barcode: '6251000000001',
  unit: 'piece',
  unit_value: '1.000',
  sale_type: 'unit',
  unit_price_syp: '10000.00',
  available_quantity: '3.000',
};

describe('POS cart', () => {
  it('increments scanned products without exceeding stock', () => {
    let items = addProduct([], product);
    items = addProduct(items, product);
    items = addProduct(items, product);
    items = addProduct(items, product);
    expect(items[0]?.quantity).toBe('3.000');
    expect(localSubtotal(items)).toBe(30000);
  });

  it('normalizes manually entered quantities', () => {
    const items = updateQuantity(addProduct([], product), product.variant_id, '2.5');
    expect(items[0]?.quantity).toBe('2.500');
  });
});
