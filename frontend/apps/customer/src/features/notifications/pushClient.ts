import { firebaseConfig, firebaseVapidKey, isFirebasePushConfigured } from '@/app/config';
import type { Messaging } from '@firebase/messaging';

export interface ForegroundPushMessage {
  title: string;
  body: string;
  link: string | null;
}

export async function isPushBrowserSupported(): Promise<boolean> {
  if (!isFirebasePushConfigured || !('Notification' in window) || !('serviceWorker' in navigator)) {
    return false;
  }
  const { isSupported } = await import('@firebase/messaging');
  return isSupported();
}

async function createPushClient() {
  if (!isFirebasePushConfigured) throw new Error('Firebase push is not configured.');
  const [{ getApp, getApps, initializeApp }, messagingApi] = await Promise.all([
    import('@firebase/app'),
    import('@firebase/messaging'),
  ]);
  if (!(await messagingApi.isSupported()))
    throw new Error('Push is not supported by this browser.');

  const app = getApps().length > 0 ? getApp() : initializeApp(firebaseConfig);
  const serviceWorkerUrl = import.meta.env.DEV
    ? '/src/firebase-messaging-sw.ts'
    : '/firebase-messaging-sw.js';
  const serviceWorkerRegistration = await navigator.serviceWorker.register(serviceWorkerUrl, {
    scope: '/',
    type: 'module',
  });
  const messaging = messagingApi.getMessaging(app);
  return { messaging, serviceWorkerRegistration, messagingApi };
}

let clientPromise: ReturnType<typeof createPushClient> | null = null;

async function getPushClient(): Promise<{
  messaging: Messaging;
  serviceWorkerRegistration: ServiceWorkerRegistration;
  messagingApi: Awaited<ReturnType<typeof createPushClient>>['messagingApi'];
}> {
  clientPromise ??= createPushClient();
  try {
    return await clientPromise;
  } catch (error) {
    clientPromise = null;
    throw error;
  }
}

export async function registerPushInstallation(): Promise<string> {
  const { messaging, messagingApi, serviceWorkerRegistration } = await getPushClient();
  return new Promise<string>((resolve, reject) => {
    let settled = false;
    const finish = (callback: () => void) => {
      if (settled) return;
      settled = true;
      window.clearTimeout(timeoutId);
      unsubscribe();
      callback();
    };
    const unsubscribe = messagingApi.onRegistered(messaging, (installationId) => {
      finish(() => resolve(installationId));
    });
    const timeoutId = window.setTimeout(() => {
      finish(() => reject(new Error('Firebase registration timed out.')));
    }, 15_000);

    void messagingApi
      .register(messaging, {
        vapidKey: firebaseVapidKey,
        serviceWorkerRegistration,
      })
      .catch((error: unknown) => finish(() => reject(asError(error))));
  });
}

export async function unregisterPushInstallation(): Promise<string | null> {
  const { messaging, messagingApi } = await getPushClient();
  return new Promise<string | null>((resolve, reject) => {
    let settled = false;
    const finish = (callback: () => void) => {
      if (settled) return;
      settled = true;
      window.clearTimeout(timeoutId);
      unsubscribe();
      callback();
    };
    const unsubscribe = messagingApi.onUnregistered(messaging, (installationId) => {
      finish(() => resolve(installationId));
    });
    const timeoutId = window.setTimeout(() => finish(() => resolve(null)), 5_000);
    void messagingApi
      .unregister(messaging)
      .catch((error: unknown) => finish(() => reject(asError(error))));
  });
}

function asError(error: unknown): Error {
  return error instanceof Error
    ? error
    : new Error('Firebase push operation failed.', { cause: error });
}

export async function subscribeToForegroundPush(
  listener: (message: ForegroundPushMessage) => void,
): Promise<() => void> {
  const { messaging, messagingApi } = await getPushClient();
  return messagingApi.onMessage(messaging, (payload) => {
    listener({
      title: payload.notification?.title ?? '',
      body: payload.notification?.body ?? '',
      link: safeSameOriginLink(payload.data?.link ?? payload.fcmOptions?.link),
    });
  });
}

function safeSameOriginLink(value: string | undefined): string | null {
  if (!value) return null;
  try {
    const url = new URL(value, window.location.origin);
    return url.origin === window.location.origin ? `${url.pathname}${url.search}${url.hash}` : null;
  } catch {
    return null;
  }
}
