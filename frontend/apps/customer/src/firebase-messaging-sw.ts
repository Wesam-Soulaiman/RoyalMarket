import { getApp, getApps, initializeApp } from '@firebase/app';
import { getMessaging, isSupported } from '@firebase/messaging/sw';

import { firebaseConfig, isFirebasePushConfigured } from '@/app/config';

if (isFirebasePushConfigured) {
  void isSupported().then((supported) => {
    if (!supported) return;
    const app = getApps().length > 0 ? getApp() : initializeApp(firebaseConfig);
    getMessaging(app);
  });
}
