import NotificationsActiveRoundedIcon from '@mui/icons-material/NotificationsActiveRounded';
import { Alert, Button, Snackbar } from '@mui/material';
import { storefrontApi } from '@royalmarket/api-client';
import { useQueryClient } from '@tanstack/react-query';
import { useCallback, useEffect, useMemo, useRef, useState, type PropsWithChildren } from 'react';
import { useTranslation } from 'react-i18next';

import { isFirebasePushConfigured, storefrontQueryKeys, storefrontSlug } from '@/app/config';
import { useCustomerSession } from '@/features/auth/useCustomerAuth';
import { PushNotificationsContext } from '@/features/notifications/PushNotificationsContext';
import {
  isPushBrowserSupported,
  registerPushInstallation,
  subscribeToForegroundPush,
  unregisterPushInstallation,
  type ForegroundPushMessage,
} from '@/features/notifications/pushClient';
import {
  resolvePushStatus,
  type PushNotificationStatus,
} from '@/features/notifications/pushStatus';

const PUSH_DISABLED_KEY = `royalmarket:${storefrontSlug}:push-disabled`;

export function PushNotificationsProvider({ children }: PropsWithChildren) {
  const { t, i18n } = useTranslation();
  const queryClient = useQueryClient();
  const sessionQuery = useCustomerSession();
  const [status, setStatus] = useState<PushNotificationStatus>('checking');
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<ForegroundPushMessage | null>(null);
  const installationIdRef = useRef<string | null>(null);
  const syncingRef = useRef(false);
  const language = i18n.resolvedLanguage === 'en' ? 'en' : 'ar';

  const synchronize = useCallback(async () => {
    if (!sessionQuery.data || syncingRef.current) return;
    syncingRef.current = true;
    setError(null);
    setStatus('enabling');
    try {
      const installationId = await registerPushInstallation();
      await storefrontApi.registerPushDevice(storefrontSlug, installationId, language);
      installationIdRef.current = installationId;
      localStorage.removeItem(PUSH_DISABLED_KEY);
      setStatus('enabled');
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Push registration failed.');
      setStatus('error');
    } finally {
      syncingRef.current = false;
    }
  }, [language, sessionQuery.data]);

  const enable = useCallback(async () => {
    if (!isFirebasePushConfigured) {
      setStatus('unconfigured');
      return;
    }
    const supported = await isPushBrowserSupported();
    if (!supported) {
      setStatus('unsupported');
      return;
    }
    localStorage.removeItem(PUSH_DISABLED_KEY);
    const permission = await Notification.requestPermission();
    if (permission !== 'granted') {
      setStatus(permission === 'denied' ? 'denied' : 'default');
      return;
    }
    await synchronize();
  }, [synchronize]);

  const disable = useCallback(async () => {
    localStorage.setItem(PUSH_DISABLED_KEY, 'true');
    setError(null);
    const knownInstallationId = installationIdRef.current;
    try {
      if (knownInstallationId && sessionQuery.data) {
        await storefrontApi.unregisterPushDevice(storefrontSlug, knownInstallationId);
      }
      const removedInstallationId = isFirebasePushConfigured
        ? await unregisterPushInstallation()
        : null;
      if (!knownInstallationId && removedInstallationId && sessionQuery.data) {
        await storefrontApi.unregisterPushDevice(storefrontSlug, removedInstallationId);
      }
      installationIdRef.current = null;
      setStatus('disabled');
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Push unregistration failed.');
      setStatus('error');
      throw caught;
    }
  }, [sessionQuery.data]);

  useEffect(() => {
    let cancelled = false;
    const inspect = async () => {
      const supported = await isPushBrowserSupported();
      if (cancelled) return;
      const permission = 'Notification' in window ? Notification.permission : 'default';
      const locallyDisabled = localStorage.getItem(PUSH_DISABLED_KEY) === 'true';
      const resolved = resolvePushStatus(
        isFirebasePushConfigured,
        supported,
        permission,
        locallyDisabled,
      );
      setStatus(resolved);
      if (
        resolved === 'checking' &&
        sessionQuery.data &&
        !sessionQuery.isPending &&
        !locallyDisabled
      ) {
        await synchronize();
      }
    };
    void inspect();
    return () => {
      cancelled = true;
    };
  }, [sessionQuery.data, sessionQuery.isPending, synchronize]);

  useEffect(() => {
    if (!isFirebasePushConfigured) return;
    let unsubscribe: (() => void) | undefined;
    let cancelled = false;
    void subscribeToForegroundPush((incoming) => {
      setMessage(incoming);
      void queryClient.invalidateQueries({
        queryKey: storefrontQueryKeys.customerOrders(1).slice(0, 3),
      });
    })
      .then((listener) => {
        if (cancelled) listener();
        else unsubscribe = listener;
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
      unsubscribe?.();
    };
  }, [queryClient]);

  const value = useMemo(
    () => ({ status, error, enable, disable }),
    [disable, enable, error, status],
  );

  return (
    <PushNotificationsContext.Provider value={value}>
      {children}
      <Snackbar
        open={message !== null}
        autoHideDuration={8_000}
        onClose={() => setMessage(null)}
        anchorOrigin={{ vertical: 'top', horizontal: 'center' }}
      >
        <Alert
          severity="info"
          icon={<NotificationsActiveRoundedIcon />}
          onClose={() => setMessage(null)}
          action={
            message?.link ? (
              <Button
                color="inherit"
                size="small"
                onClick={() => {
                  const link = message.link;
                  setMessage(null);
                  if (link) window.location.assign(link);
                }}
              >
                {t('push.open')}
              </Button>
            ) : undefined
          }
        >
          <strong>{message?.title}</strong>
          {message?.body ? <div>{message.body}</div> : null}
        </Alert>
      </Snackbar>
    </PushNotificationsContext.Provider>
  );
}
