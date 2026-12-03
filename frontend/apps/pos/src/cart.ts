import type { POSProduct } from '@royalmarket/api-client';

export interface CartItem {
  product: POSProduct;
  quantity: string;
}

export function addProduct(items: CartItem[], product: POSProduct): CartItem[] {
  const existing = items.find((item) => item.product.variant_id === product.variant_id);
  if (!existing) return [...items, { product, quantity: '1.000' }];
  if (product.sale_type === 'weight') return items;
  const next = Math.min(Number(existing.quantity) + 1, Number(product.available_quantity));
  return items.map((item) =>
    item.product.variant_id === product.variant_id ? { ...item, quantity: next.toFixed(3) } : item,
  );
}

export function updateQuantity(items: CartItem[], variantId: string, value: string): CartItem[] {
  const number = Number(value);
  if (!Number.isFinite(number) || number <= 0) return items;
  return items.map((item) => {
    if (item.product.variant_id !== variantId) return item;
    const limited = Math.min(number, Number(item.product.available_quantity));
    return { ...item, quantity: limited.toFixed(3) };
  });
}

export function removeProduct(items: CartItem[], variantId: string): CartItem[] {
  return items.filter((item) => item.product.variant_id !== variantId);
}

export function localSubtotal(items: CartItem[]): number {
  return items.reduce(
    (total, item) => total + Number(item.quantity) * Number(item.product.unit_price_syp),
    0,
  );
}
