import type { CategoryTreeNode } from '@royalmarket/api-client';
import { describe, expect, it } from 'vitest';

import {
  filterCategoryTree,
  flattenCategoryTree,
  getUnavailableParentIds,
} from '@/features/catalog/categories/categoryTree';
import { slugifyCatalogName } from '@/features/catalog/catalogUtils';

const tree: CategoryTreeNode[] = [
  {
    id: 'cleaning',
    parent_id: null,
    name_ar: 'منظفات',
    name_en: 'Cleaning',
    slug: 'cleaning',
    description_ar: '',
    description_en: '',
    sort_order: 1,
    is_active: true,
    children: [
      {
        id: 'nora',
        parent_id: 'cleaning',
        name_ar: 'نورا',
        name_en: 'Nora',
        slug: 'nora',
        description_ar: '',
        description_en: '',
        sort_order: 1,
        is_active: true,
        children: [
          {
            id: 'dish-soap',
            parent_id: 'nora',
            name_ar: 'سائل جلي',
            name_en: 'Dish soap',
            slug: 'dish-soap',
            description_ar: '',
            description_en: '',
            sort_order: 1,
            is_active: false,
            children: [],
          },
        ],
      },
    ],
  },
  {
    id: 'drinks',
    parent_id: null,
    name_ar: 'مشروبات',
    name_en: 'Drinks',
    slug: 'drinks',
    description_ar: '',
    description_en: '',
    sort_order: 2,
    is_active: true,
    children: [],
  },
];

describe('category tree helpers', () => {
  it('keeps ancestors visible when a descendant matches the search', () => {
    const result = filterCategoryTree(tree, 'Nora', true);

    expect(result).toHaveLength(1);
    expect(result[0]?.id).toBe('cleaning');
    expect(result[0]?.children[0]?.id).toBe('nora');
  });

  it('removes inactive categories when hidden categories are disabled', () => {
    const result = filterCategoryTree(tree, '', false);

    expect(result[0]?.children[0]?.children).toEqual([]);
  });

  it('marks a category and all descendants as invalid parents', () => {
    expect([...getUnavailableParentIds('nora', tree)]).toEqual(['nora', 'dish-soap']);
  });

  it('flattens categories in display order and tracks their depth', () => {
    expect(flattenCategoryTree(tree).map(({ category, depth }) => [category.id, depth])).toEqual([
      ['cleaning', 0],
      ['nora', 1],
      ['dish-soap', 2],
      ['drinks', 0],
    ]);
  });

  it('creates a URL-safe slug from an English name', () => {
    expect(slugifyCatalogName('  Dish Soap & Colors  ')).toBe('dish-soap-colors');
  });
});
