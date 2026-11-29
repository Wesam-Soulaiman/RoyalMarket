import { describe, expect, it } from 'vitest';

import {
  getReachedTrackingIndex,
  isProblemOrderStatus,
  isTerminalOrderStatus,
} from './orderTracking';

describe('order tracking', () => {
  it('keeps active orders refreshable until a terminal state', () => {
    expect(isTerminalOrderStatus('out_for_delivery')).toBe(false);
    expect(isTerminalOrderStatus('delivery_failed')).toBe(false);
    expect(isTerminalOrderStatus('delivered')).toBe(true);
    expect(isTerminalOrderStatus('cancelled')).toBe(true);
  });

  it('distinguishes exceptional statuses from the normal delivery journey', () => {
    expect(isProblemOrderStatus('rejected')).toBe(true);
    expect(isProblemOrderStatus('delivery_failed')).toBe(true);
    expect(isProblemOrderStatus('picking')).toBe(false);
  });

  it('uses status history to preserve the last reached delivery stage', () => {
    expect(
      getReachedTrackingIndex('delivery_failed', [
        {
          id: 'event-1',
          from_status: 'ready',
          to_status: 'out_for_delivery',
          reason: '',
          created_at: '2026-11-28T12:00:00Z',
        },
        {
          id: 'event-2',
          from_status: 'out_for_delivery',
          to_status: 'delivery_failed',
          reason: 'Customer unavailable',
          created_at: '2026-11-28T13:00:00Z',
        },
      ]),
    ).toBe(4);
  });
});
