import { describe, expect, it } from 'vitest';

import { calculateCheckoutTotals } from '@/features/checkout/checkout';
import type { CartItem } from '@/store/shopStore';

const item = (priceSyp: string, quantity: number): CartItem => ({
  productId: 'product',
  productSlug: 'product',
  productNameAr: 'منتج',
  productNameEn: 'Product',
  variantId: `${priceSyp}-${quantity}`,
  variantNameAr: 'قطعة',
  variantNameEn: 'Piece',
  imageUrl: null,
  unit: 'piece',
  unitValue: '1',
  saleType: 'unit',
  priceSyp,
  originalPrice: priceSyp,
  originalCurrency: 'SYP',
  quantity,
});

const zone = {
  id: 'zone',
  name_ar: 'داخل البلدة',
  name_en: 'Town',
  delivery_fee_syp: '10000.00',
  minimum_order_syp: '25000.00',
  free_delivery_threshold_syp: '100000.00',
};

describe('calculateCheckoutTotals', () => {
  it('adds the zone fee and reports the missing minimum', () => {
    expect(calculateCheckoutTotals([item('10000', 2)], zone)).toEqual({
      subtotal: 20000,
      deliveryFee: 10000,
      total: 30000,
      minimumRemaining: 5000,
    });
  });

  it('makes delivery free at the configured threshold', () => {
    expect(calculateCheckoutTotals([item('50000', 2)], zone)).toEqual({
      subtotal: 100000,
      deliveryFee: 0,
      total: 100000,
      minimumRemaining: 0,
    });
  });
});
