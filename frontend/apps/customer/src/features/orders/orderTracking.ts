import type { OrderStatus, StorefrontOrderStatusEvent } from '@royalmarket/api-client';

export const trackingStatuses = [
  'new',
  'accepted',
  'picking',
  'ready',
  'out_for_delivery',
  'delivered',
] as const satisfies readonly OrderStatus[];

const terminalStatuses = new Set<OrderStatus>([
  'delivered',
  'rejected',
  'cancelled',
  'partially_returned',
  'returned',
]);

const problemStatuses = new Set<OrderStatus>(['rejected', 'cancelled', 'delivery_failed']);

export function isTerminalOrderStatus(status: OrderStatus): boolean {
  return terminalStatuses.has(status);
}

export function isProblemOrderStatus(status: OrderStatus): boolean {
  return problemStatuses.has(status);
}

export function getReachedTrackingIndex(
  status: OrderStatus,
  events: StorefrontOrderStatusEvent[],
): number {
  const reachedStatuses = new Set<OrderStatus>(['new', status]);
  for (const event of events) {
    if (event.from_status) reachedStatuses.add(event.from_status);
    reachedStatuses.add(event.to_status);
  }

  if (status === 'partially_returned' || status === 'returned') {
    reachedStatuses.add('delivered');
  }

  return trackingStatuses.reduce(
    (latest, stage, index) => (reachedStatuses.has(stage) ? index : latest),
    0,
  );
}
