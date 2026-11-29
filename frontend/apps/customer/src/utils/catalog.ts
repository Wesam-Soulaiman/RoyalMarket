import type {
  ProductCurrency,
  StorefrontCategoryNode,
  StorefrontProduct,
  StorefrontProductVariant,
} from '@royalmarket/api-client';

export function localized(value: { name_ar: string; name_en: string }, language: string): string {
  return language === 'en' ? value.name_en || value.name_ar : value.name_ar || value.name_en;
}

export function localizedDescription(
  value: { description_ar: string; description_en: string },
  language: string,
): string {
  return language === 'en'
    ? value.description_en || value.description_ar
    : value.description_ar || value.description_en;
}

export function defaultVariant(product: StorefrontProduct): StorefrontProductVariant | null {
  return product.variants.find((variant) => variant.is_default) ?? product.variants[0] ?? null;
}

export function effectivePrice(variant: StorefrontProductVariant): {
  amount: string;
  currency: ProductCurrency;
  oldAmount: string | null;
} {
  const sypAmount = variant.offer_price_syp ?? variant.sale_price_syp;
  if (sypAmount !== null) {
    return {
      amount: sypAmount,
      currency: 'SYP',
      oldAmount: variant.offer_price_syp ? variant.sale_price_syp : null,
    };
  }
  return {
    amount: variant.offer_price ?? variant.sale_price,
    currency: variant.sale_currency,
    oldAmount: variant.offer_price ? variant.sale_price : null,
  };
}

export function formatPrice(amount: string, currency: ProductCurrency, language: string): string {
  const value = Number(amount);
  const formatted = new Intl.NumberFormat(language === 'en' ? 'en-US' : 'ar-SY', {
    maximumFractionDigits: currency === 'SYP' ? 0 : 2,
  }).format(Number.isFinite(value) ? value : 0);
  return currency === 'SYP' ? `${formatted} ${language === 'en' ? 'SYP' : 'ل.س'}` : `$${formatted}`;
}

export function flattenCategories(categories: StorefrontCategoryNode[]): StorefrontCategoryNode[] {
  return categories.flatMap((category) => [category, ...flattenCategories(category.children)]);
}

export function discountPercent(variant: StorefrontProductVariant): number | null {
  if (variant.offer_price === null) return null;
  const sale = Number(variant.sale_price);
  const offer = Number(variant.offer_price);
  if (!Number.isFinite(sale) || !Number.isFinite(offer) || sale <= 0 || offer >= sale) return null;
  return Math.round(((sale - offer) / sale) * 100);
}
