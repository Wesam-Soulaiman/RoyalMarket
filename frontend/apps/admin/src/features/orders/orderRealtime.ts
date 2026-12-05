export type OrderRealtimeStatus =
  'disabled' | 'connecting' | 'connected' | 'reconnecting' | 'polling';

export interface OrderRealtimeEvent {
  type: 'order.event';
  version: 1;
  event_id: string;
  event_kind: 'created' | 'status_changed';
  organization_id: string;
  occurred_at: string;
  order: {
    id: string;
    order_number: string;
    status: string;
    previous_status: string | null;
    customer_name: string;
    total_syp: string;
    updated_at: string;
  };
}

interface BrowserLocation {
  origin: string;
  protocol: string;
}

const defaultBaseUrl = import.meta.env.VITE_WS_BASE_URL ?? '/ws';

export function buildOrderWebSocketUrl(
  organizationId: string,
  baseUrl = defaultBaseUrl,
  browserLocation: BrowserLocation = window.location,
): string {
  const url = new URL(baseUrl, browserLocation.origin);
  if (url.protocol === 'http:') url.protocol = 'ws:';
  if (url.protocol === 'https:') url.protocol = 'wss:';
  if (url.protocol !== 'ws:' && url.protocol !== 'wss:') {
    url.protocol = browserLocation.protocol === 'https:' ? 'wss:' : 'ws:';
  }
  const basePath = url.pathname.replace(/\/+$/, '');
  url.pathname = `${basePath}/organizations/${encodeURIComponent(organizationId)}/orders/`;
  url.search = '';
  url.hash = '';
  return url.toString();
}

export function parseOrderRealtimeEvent(value: unknown): OrderRealtimeEvent | null {
  if (!isRecord(value) || value.type !== 'order.event' || value.version !== 1) return null;
  if (
    typeof value.event_id !== 'string' ||
    (value.event_kind !== 'created' && value.event_kind !== 'status_changed') ||
    typeof value.organization_id !== 'string' ||
    typeof value.occurred_at !== 'string' ||
    !isRecord(value.order)
  ) {
    return null;
  }
  const order = value.order;
  if (
    typeof order.id !== 'string' ||
    typeof order.order_number !== 'string' ||
    typeof order.status !== 'string' ||
    (order.previous_status !== null && typeof order.previous_status !== 'string') ||
    typeof order.customer_name !== 'string' ||
    typeof order.total_syp !== 'string' ||
    typeof order.updated_at !== 'string'
  ) {
    return null;
  }
  return value as unknown as OrderRealtimeEvent;
}

export function closeWebSocketSafely(socket: WebSocket, reason: string): void {
  socket.onmessage = null;
  socket.onerror = null;
  socket.onclose = null;

  if (socket.readyState === WebSocket.CONNECTING) {
    socket.onopen = () => {
      socket.onopen = null;
      if (socket.readyState === WebSocket.OPEN) socket.close(1000, reason);
    };
    return;
  }

  socket.onopen = null;
  if (socket.readyState === WebSocket.OPEN) socket.close(1000, reason);
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}
