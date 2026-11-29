import type { StorefrontDeliveryZone } from '@royalmarket/api-client';

import type { CartItem } from '@/store/shopStore';

export interface CheckoutTotals {
  subtotal: number;
  deliveryFee: number;
  total: number;
  minimumRemaining: number;
}

export function calculateCheckoutTotals(
  cart: CartItem[],
  zone: StorefrontDeliveryZone | undefined,
): CheckoutTotals {
  const subtotal = cart.reduce(
    (total, item) => total + Number(item.priceSyp ?? 0) * item.quantity,
    0,
  );
  const minimum = Number(zone?.minimum_order_syp ?? 0);
  const freeThreshold = zone?.free_delivery_threshold_syp
    ? Number(zone.free_delivery_threshold_syp)
    : null;
  const baseFee = Number(zone?.delivery_fee_syp ?? 0);
  const deliveryFee = freeThreshold !== null && subtotal >= freeThreshold ? 0 : baseFee;
  return {
    subtotal,
    deliveryFee,
    total: subtotal + deliveryFee,
    minimumRemaining: Math.max(0, minimum - subtotal),
  };
}
