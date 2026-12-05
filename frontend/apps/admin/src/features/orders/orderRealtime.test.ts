import { describe, expect, it, vi } from 'vitest';

import {
  buildOrderWebSocketUrl,
  closeWebSocketSafely,
  parseOrderRealtimeEvent,
} from './orderRealtime';

describe('order realtime protocol', () => {
  it('builds a same-host websocket URL for development and HTTPS production', () => {
    expect(
      buildOrderWebSocketUrl('org-1', '/ws', {
        origin: 'http://localhost:5173',
        protocol: 'http:',
      }),
    ).toBe('ws://localhost:5173/ws/organizations/org-1/orders/');
    expect(
      buildOrderWebSocketUrl('org-2', '/ws', {
        origin: 'https://admin.royal.example',
        protocol: 'https:',
      }),
    ).toBe('wss://admin.royal.example/ws/organizations/org-2/orders/');
  });

  it('preserves an explicitly configured websocket host', () => {
    expect(
      buildOrderWebSocketUrl('org-3', 'wss://realtime.royal.example/socket', {
        origin: 'https://admin.royal.example',
        protocol: 'https:',
      }),
    ).toBe('wss://realtime.royal.example/socket/organizations/org-3/orders/');
  });

  it('accepts versioned order events and rejects unsupported messages', () => {
    const message = {
      type: 'order.event',
      version: 1,
      event_id: 'event-1',
      event_kind: 'created',
      organization_id: 'org-1',
      occurred_at: '2026-12-03T12:00:00Z',
      order: {
        id: 'order-1',
        order_number: 'ORD-00000001',
        status: 'new',
        previous_status: null,
        customer_name: 'Customer',
        total_syp: '120000.00',
        updated_at: '2026-12-03T12:00:00Z',
      },
    };
    expect(parseOrderRealtimeEvent(message)).toEqual(message);
    expect(parseOrderRealtimeEvent({ ...message, version: 2 })).toBeNull();
    expect(parseOrderRealtimeEvent({ type: 'pong' })).toBeNull();
  });

  it('waits for a connecting socket to open before closing it', () => {
    const close = vi.fn();
    const socket = {
      readyState: WebSocket.CONNECTING,
      onopen: null,
      onmessage: vi.fn(),
      onerror: vi.fn(),
      onclose: vi.fn(),
      close,
    } as unknown as WebSocket;

    closeWebSocketSafely(socket, 'StrictMode cleanup');

    expect(close).not.toHaveBeenCalled();
    expect(socket.onmessage).toBeNull();
    expect(socket.onerror).toBeNull();
    expect(socket.onclose).toBeNull();

    Object.defineProperty(socket, 'readyState', { configurable: true, value: WebSocket.OPEN });
    socket.onopen?.call(socket, new Event('open'));

    expect(close).toHaveBeenCalledWith(1000, 'StrictMode cleanup');
  });

  it('closes an open socket immediately', () => {
    const close = vi.fn();
    const socket = {
      readyState: WebSocket.OPEN,
      onopen: vi.fn(),
      onmessage: vi.fn(),
      onerror: vi.fn(),
      onclose: vi.fn(),
      close,
    } as unknown as WebSocket;

    closeWebSocketSafely(socket, 'Client navigation');

    expect(close).toHaveBeenCalledWith(1000, 'Client navigation');
    expect(socket.onopen).toBeNull();
  });
});
