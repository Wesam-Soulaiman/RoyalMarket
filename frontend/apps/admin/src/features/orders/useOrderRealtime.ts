import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { useNavigate } from 'react-router-dom';
import { toast } from 'react-toastify';

import {
  buildOrderWebSocketUrl,
  closeWebSocketSafely,
  parseOrderRealtimeEvent,
  type OrderRealtimeEvent,
  type OrderRealtimeStatus,
} from '@/features/orders/orderRealtime';

const HEARTBEAT_INTERVAL_MS = 25_000;
const FALLBACK_POLL_INTERVAL_MS = 15_000;
const MAX_SEEN_EVENTS = 200;

interface UseOrderRealtimeOptions {
  organizationId: string;
  enabled: boolean;
}

export function useOrderRealtime({
  organizationId,
  enabled,
}: UseOrderRealtimeOptions): OrderRealtimeStatus {
  const [status, setStatus] = useState<OrderRealtimeStatus>(() =>
    typeof WebSocket === 'undefined' ? 'polling' : 'connecting',
  );
  const seenEventIds = useRef(new Set<string>());
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { t, i18n } = useTranslation('orders');

  const refreshOrderData = useCallback(() => {
    if (!organizationId) return;
    void Promise.all([
      queryClient.invalidateQueries({ queryKey: ['orders', organizationId] }),
      queryClient.invalidateQueries({ queryKey: ['delivery', organizationId] }),
      queryClient.invalidateQueries({ queryKey: ['dashboard-report', organizationId] }),
    ]);
  }, [organizationId, queryClient]);

  const handleOrderEvent = useCallback(
    (event: OrderRealtimeEvent) => {
      if (event.organization_id !== organizationId || seenEventIds.current.has(event.event_id)) {
        return;
      }
      seenEventIds.current.add(event.event_id);
      if (seenEventIds.current.size > MAX_SEEN_EVENTS) {
        const oldestEventId = seenEventIds.current.values().next().value;
        if (typeof oldestEventId === 'string') seenEventIds.current.delete(oldestEventId);
      }
      refreshOrderData();
      if (event.event_kind !== 'created') return;

      const locale = i18n.resolvedLanguage === 'en' ? 'en-US' : 'ar-SY';
      const numericTotal = Number(event.order.total_syp);
      const total = Number.isFinite(numericTotal)
        ? new Intl.NumberFormat(locale, { maximumFractionDigits: 0 }).format(numericTotal)
        : event.order.total_syp;
      toast.info(
        `${t('realtime.newOrder', { number: event.order.order_number })} — ${t(
          'realtime.newOrderDetails',
          { customer: event.order.customer_name, total },
        )}`,
        {
          toastId: `order-realtime-${event.event_id}`,
          autoClose: 8_000,
          onClick: () => void navigate('/orders'),
        },
      );
      playNewOrderTone();
    },
    [i18n.resolvedLanguage, navigate, organizationId, refreshOrderData, t],
  );

  useEffect(() => {
    seenEventIds.current.clear();
  }, [organizationId]);

  useEffect(() => {
    if (!enabled || !organizationId || typeof WebSocket === 'undefined') return;

    let disposed = false;
    let socket: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let heartbeatTimer: number | null = null;
    let reconnectAttempt = 0;

    const clearHeartbeat = () => {
      if (heartbeatTimer !== null) window.clearInterval(heartbeatTimer);
      heartbeatTimer = null;
    };
    const scheduleReconnect = () => {
      if (disposed || reconnectTimer !== null) return;
      setStatus('reconnecting');
      const delay = Math.min(15_000, 1_000 * 2 ** Math.min(reconnectAttempt, 4));
      reconnectAttempt += 1;
      reconnectTimer = window.setTimeout(() => {
        reconnectTimer = null;
        connect();
      }, delay);
    };
    const connect = () => {
      if (disposed || !navigator.onLine) {
        setStatus('reconnecting');
        return;
      }
      setStatus(reconnectAttempt === 0 ? 'connecting' : 'reconnecting');
      let nextSocket: WebSocket;
      try {
        nextSocket = new WebSocket(buildOrderWebSocketUrl(organizationId));
      } catch {
        setStatus('polling');
        scheduleReconnect();
        return;
      }
      socket = nextSocket;
      nextSocket.onopen = () => {
        if (disposed || socket !== nextSocket) {
          closeWebSocketSafely(nextSocket, 'Superseded connection');
          return;
        }
        reconnectAttempt = 0;
        setStatus('connected');
        clearHeartbeat();
        heartbeatTimer = window.setInterval(() => {
          if (socket?.readyState === WebSocket.OPEN) {
            socket.send(JSON.stringify({ type: 'ping', sent_at: new Date().toISOString() }));
          }
        }, HEARTBEAT_INTERVAL_MS);
      };
      nextSocket.onmessage = (messageEvent) => {
        try {
          const event = parseOrderRealtimeEvent(JSON.parse(String(messageEvent.data)));
          if (event !== null) handleOrderEvent(event);
        } catch {
          // Ignore unsupported protocol messages such as heartbeat responses.
        }
      };
      nextSocket.onerror = () => {
        setStatus('polling');
        if (nextSocket.readyState === WebSocket.OPEN) nextSocket.close();
      };
      nextSocket.onclose = () => {
        if (socket !== nextSocket) return;
        clearHeartbeat();
        socket = null;
        scheduleReconnect();
      };
    };
    const reconnectNow = () => {
      if (
        disposed ||
        socket?.readyState === WebSocket.CONNECTING ||
        socket?.readyState === WebSocket.OPEN
      ) {
        return;
      }
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      reconnectTimer = null;
      connect();
    };
    const handleOffline = () => {
      setStatus('reconnecting');
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      reconnectTimer = null;
      clearHeartbeat();
      const currentSocket = socket;
      socket = null;
      if (currentSocket !== null) closeWebSocketSafely(currentSocket, 'Browser offline');
    };

    window.addEventListener('online', reconnectNow);
    window.addEventListener('offline', handleOffline);
    connect();
    return () => {
      disposed = true;
      window.removeEventListener('online', reconnectNow);
      window.removeEventListener('offline', handleOffline);
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      clearHeartbeat();
      const currentSocket = socket;
      socket = null;
      if (currentSocket !== null) closeWebSocketSafely(currentSocket, 'Client navigation');
    };
  }, [enabled, handleOrderEvent, organizationId]);

  useEffect(() => {
    if (!enabled || !organizationId || status === 'disabled' || status === 'connected') return;
    const fallbackTimer = window.setInterval(refreshOrderData, FALLBACK_POLL_INTERVAL_MS);
    return () => window.clearInterval(fallbackTimer);
  }, [enabled, organizationId, refreshOrderData, status]);

  return enabled && organizationId ? status : 'disabled';
}

function playNewOrderTone(): void {
  try {
    const audioContext = new AudioContext();
    const oscillator = audioContext.createOscillator();
    const gain = audioContext.createGain();
    oscillator.type = 'sine';
    oscillator.frequency.setValueAtTime(880, audioContext.currentTime);
    oscillator.frequency.setValueAtTime(1_100, audioContext.currentTime + 0.12);
    gain.gain.setValueAtTime(0.0001, audioContext.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.18, audioContext.currentTime + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, audioContext.currentTime + 0.28);
    oscillator.connect(gain);
    gain.connect(audioContext.destination);
    oscillator.start();
    oscillator.stop(audioContext.currentTime + 0.3);
    oscillator.addEventListener('ended', () => void audioContext.close(), { once: true });
  } catch {
    // Browsers may block audio before the first user interaction; the visual toast still appears.
  }
}
