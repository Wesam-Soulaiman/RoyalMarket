import { createContext, useContext } from 'react';

import type { PushNotificationStatus } from '@/features/notifications/pushStatus';

export interface PushNotificationsContextValue {
  status: PushNotificationStatus;
  error: string | null;
  enable: () => Promise<void>;
  disable: () => Promise<void>;
}

export const PushNotificationsContext = createContext<PushNotificationsContextValue | null>(null);

export function usePushNotifications(): PushNotificationsContextValue {
  const value = useContext(PushNotificationsContext);
  if (!value)
    throw new Error('usePushNotifications must be used inside PushNotificationsProvider.');
  return value;
}
