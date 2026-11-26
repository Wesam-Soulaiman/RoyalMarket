import { describe, expect, it } from 'vitest';

import { formatProductPrice, getDefaultVariant, getProductPageCount } from './productList';

describe('product list helpers', () => {
  it('calculates a non-zero page count', () => {
    expect(getProductPageCount(0)).toBe(1);
    expect(getProductPageCount(41, 20)).toBe(3);
  });

  it('chooses the explicit default variant', () => {
    const variants = [
      { id: 'first', is_default: false },
      { id: 'default', is_default: true },
    ];
    expect(getDefaultVariant({ variants } as never)?.id).toBe('default');
  });

  it('formats both supported currencies', () => {
    expect(formatProductPrice('12.50', 'USD', 'en')).toContain('$');
    expect(formatProductPrice('15000.00', 'SYP', 'en')).toContain('15,000');
  });
});
