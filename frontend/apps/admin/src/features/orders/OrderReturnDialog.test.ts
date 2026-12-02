import type { CustomerOrder, InvoiceLine } from '@royalmarket/api-client';
import { describe, expect, it } from 'vitest';

import { estimateLineRefund } from '@/features/orders/orderReturnUtils';

describe('estimateLineRefund', () => {
  it('applies the invoice discount and preserves the exact remaining refund', () => {
    const invoice = {
      subtotal_syp: '120000.00',
      discount_syp: '10000.00',
    } as NonNullable<CustomerOrder['invoice']>;
    const line = {
      quantity: '2.000',
      line_total_syp: '120000.00',
      returned_quantity: '0.000',
      remaining_returnable_quantity: '2.000',
      refunded_amount_syp: '0.00',
    } as InvoiceLine;

    expect(estimateLineRefund(invoice, line, '1.000')).toBe(55000);

    const remainingLine = {
      ...line,
      returned_quantity: '1.000',
      remaining_returnable_quantity: '1.000',
      refunded_amount_syp: '55000.00',
    };
    expect(estimateLineRefund(invoice, remainingLine, '1.000')).toBe(55000);
  });
});
