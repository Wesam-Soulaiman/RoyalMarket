export const BRAND_PAGE_SIZE = 25;

export const brandQueryKey = (organizationId: string) =>
  ['catalog', 'brands', organizationId] as const;

export const brandListQueryKey = (
  organizationId: string,
  page: number,
  search: string,
  showInactive: boolean,
) => [...brandQueryKey(organizationId), { page, search: search.trim(), showInactive }] as const;

export function getBrandPageCount(totalCount: number, pageSize = BRAND_PAGE_SIZE): number {
  return Math.max(1, Math.ceil(totalCount / pageSize));
}

export function getBrandInitials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return '—';
  return words
    .slice(0, 2)
    .map((word) => [...word][0] ?? '')
    .join('')
    .toLocaleUpperCase();
}
