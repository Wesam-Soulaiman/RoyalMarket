import { describe, expect, it } from 'vitest';

import {
  brandListQueryKey,
  getBrandInitials,
  getBrandPageCount,
} from '@/features/catalog/brands/brandList';

describe('brand list helpers', () => {
  it('creates stable query keys with normalized search text', () => {
    expect(brandListQueryKey('organization-1', 2, '  Noura  ', true)).toEqual([
      'catalog',
      'brands',
      'organization-1',
      { page: 2, search: 'Noura', showInactive: true },
    ]);
  });

  it('calculates the number of server pages', () => {
    expect(getBrandPageCount(0)).toBe(1);
    expect(getBrandPageCount(25)).toBe(1);
    expect(getBrandPageCount(26)).toBe(2);
  });

  it('creates bilingual-friendly initials', () => {
    expect(getBrandInitials('Royal Market')).toBe('RM');
    expect(getBrandInitials('رويال ماركت')).toBe('رم');
    expect(getBrandInitials('')).toBe('—');
  });
});
