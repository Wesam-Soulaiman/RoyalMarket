import type { CategoryTreeNode } from '@royalmarket/api-client';

export interface FlatCategory {
  category: CategoryTreeNode;
  depth: number;
}

export const categoryTreeQueryKey = (organizationId: string) =>
  ['catalog', 'categories', 'tree', organizationId] as const;

export function flattenCategoryTree(nodes: CategoryTreeNode[], depth = 0): FlatCategory[] {
  return nodes.flatMap((category) => [
    { category, depth },
    ...flattenCategoryTree(category.children, depth + 1),
  ]);
}

export function filterCategoryTree(
  nodes: CategoryTreeNode[],
  search: string,
  includeInactive: boolean,
): CategoryTreeNode[] {
  const normalizedSearch = search.trim().toLocaleLowerCase();

  return nodes.flatMap((category) => {
    if (!includeInactive && !category.is_active) return [];

    const filteredChildren = filterCategoryTree(
      category.children,
      normalizedSearch,
      includeInactive,
    );
    const searchableText = [
      category.name_ar,
      category.name_en,
      category.slug,
      category.description_ar,
      category.description_en,
    ]
      .join(' ')
      .toLocaleLowerCase();

    if (
      normalizedSearch &&
      !searchableText.includes(normalizedSearch) &&
      !filteredChildren.length
    ) {
      return [];
    }

    return [{ ...category, children: filteredChildren }];
  });
}

export function getCategoryIds(nodes: CategoryTreeNode[], onlyWithChildren = false): string[] {
  return nodes.flatMap((category) => [
    ...(onlyWithChildren && category.children.length === 0 ? [] : [category.id]),
    ...getCategoryIds(category.children, onlyWithChildren),
  ]);
}

export function getUnavailableParentIds(
  categoryId: string,
  nodes: CategoryTreeNode[],
): Set<string> {
  const unavailableIds = new Set<string>();

  function visit(categories: CategoryTreeNode[], isUnavailableBranch = false) {
    for (const category of categories) {
      const isUnavailable = isUnavailableBranch || category.id === categoryId;
      if (isUnavailable) unavailableIds.add(category.id);
      visit(category.children, isUnavailable);
    }
  }

  visit(nodes);
  return unavailableIds;
}

export function countCategories(nodes: CategoryTreeNode[]): number {
  return nodes.reduce((total, category) => total + 1 + countCategories(category.children), 0);
}

export function slugifyCategoryName(value: string): string {
  return value
    .normalize('NFKD')
    .toLocaleLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '');
}
