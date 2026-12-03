import type { POSSaleLine } from '@royalmarket/api-client';

export function estimateLineRefund(line: POSSaleLine, requestedQuantity: string): number {
  const requested = Number(requestedQuantity);
  const remainingQuantity = Number(line.remaining_returnable_quantity);
  const remainingRefund = Number(line.line_total_syp) - Number(line.refunded_syp);
  if (!Number.isFinite(requested) || requested <= 0 || remainingQuantity <= 0) return 0;
  if (requested >= remainingQuantity) return Math.max(0, remainingRefund);
  const proportional = (Number(line.line_total_syp) * requested) / Number(line.quantity);
  return Math.max(0, Math.min(Math.round(proportional * 100) / 100, remainingRefund));
}
