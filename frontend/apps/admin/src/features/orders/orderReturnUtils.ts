import type { CustomerOrder, InvoiceLine } from '@royalmarket/api-client';

export function estimateLineRefund(
  invoice: NonNullable<CustomerOrder['invoice']>,
  line: InvoiceLine,
  quantity: string,
): number {
  const requestedQuantity = Number(quantity);
  const remainingQuantity = Number(line.remaining_returnable_quantity);
  if (!Number.isFinite(requestedQuantity) || requestedQuantity <= 0 || remainingQuantity <= 0)
    return 0;
  const gross = Number(line.line_total_syp);
  const subtotal = Number(invoice.subtotal_syp);
  const allocatedDiscount = subtotal > 0 ? (Number(invoice.discount_syp) * gross) / subtotal : 0;
  const netLine = Math.max(0, gross - allocatedDiscount);
  const alreadyRefunded = Number(line.refunded_amount_syp);
  const remainingRefund = Math.max(0, netLine - alreadyRefunded);
  if (requestedQuantity >= remainingQuantity) return remainingRefund;
  return Math.min(
    remainingRefund,
    Math.round(((netLine * requestedQuantity) / Number(line.quantity)) * 100) / 100,
  );
}
