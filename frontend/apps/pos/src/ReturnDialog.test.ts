import type { POSSaleLine } from '@royalmarket/api-client';
import { describe, expect, it } from 'vitest';

import { estimateLineRefund } from '@/returnUtils';

const line: POSSaleLine = {
  id: 'line-1',
  variant: 'variant-1',
  quantity: '3.000',
  returned_quantity: '0.000',
  remaining_returnable_quantity: '3.000',
  refunded_syp: '0.00',
  original_unit_price: '10000.00',
  original_currency: 'SYP',
  exchange_rate_usd_to_syp: '15000.0000',
  unit_price_syp: '10000.00',
  gross_syp: '30000.00',
  discount_syp: '3000.00',
  line_total_syp: '27000.00',
  product_name_ar: 'منتج',
  product_name_en: 'Product',
  variant_name_ar: 'خيار',
  variant_name_en: 'Variant',
  sku: 'SKU-1',
  barcode: '6210000000001',
  unit: 'piece',
  unit_value: '1.000',
  sale_type: 'unit',
  sort_order: 0,
};

describe('estimateLineRefund', () => {
  it('uses the discounted net value for a partial return', () => {
    expect(estimateLineRefund(line, '1.000')).toBe(9000);
  });

  it('preserves the exact remaining amount on the last return', () => {
    expect(
      estimateLineRefund(
        {
          ...line,
          returned_quantity: '2.000',
          remaining_returnable_quantity: '1.000',
          refunded_syp: '18000.00',
        },
        '1.000',
      ),
    ).toBe(9000);
  });
});
