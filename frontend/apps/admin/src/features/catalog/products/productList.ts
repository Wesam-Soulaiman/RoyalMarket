import type { Product, ProductCurrency } from '@royalmarket/api-client';

export const PRODUCT_PAGE_SIZE = 20;

export const productQueryKey = (organizationId: string) =>
  ['catalog', 'products', organizationId] as const;

export const productListQueryKey = (
  organizationId: string,
  page: number,
  search: string,
  showInactive: boolean,
  categoryId: string,
  brandId: string,
) =>
  [
    ...productQueryKey(organizationId),
    {
      page,
      search: search.trim(),
      showInactive,
      categoryId,
      brandId,
    },
  ] as const;

export function getProductPageCount(totalCount: number, pageSize = PRODUCT_PAGE_SIZE): number {
  return Math.max(1, Math.ceil(totalCount / pageSize));
}

export function getDefaultVariant(product: Product) {
  return product.variants.find((variant) => variant.is_default) ?? product.variants[0] ?? null;
}

export function formatProductPrice(
  value: string,
  currency: ProductCurrency,
  language: 'ar' | 'en',
): string {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return `${value} ${currency}`;
  return new Intl.NumberFormat(language === 'ar' ? 'ar-SY' : 'en-US', {
    style: 'currency',
    currency,
    maximumFractionDigits: currency === 'SYP' ? 0 : 2,
  }).format(amount);
}
