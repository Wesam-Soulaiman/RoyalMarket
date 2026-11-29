import { describe, expect, it } from 'vitest';

import { discountPercent, formatPrice } from '@/utils/catalog';

describe('storefront catalog utilities', () => {
  it('formats Syrian pound prices without decimals', () => {
    expect(formatPrice('26000.00', 'SYP', 'en')).toBe('26,000 SYP');
  });

  it('calculates the offer discount percentage', () => {
    expect(
      discountPercent({ sale_price: '200', offer_price: '150' } as Parameters<
        typeof discountPercent
      >[0]),
    ).toBe(25);
  });
});
