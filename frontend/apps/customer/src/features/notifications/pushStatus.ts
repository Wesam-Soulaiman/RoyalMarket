export type PushNotificationStatus =
  | 'checking'
  | 'unconfigured'
  | 'unsupported'
  | 'default'
  | 'denied'
  | 'enabling'
  | 'enabled'
  | 'disabled'
  | 'error';

export function resolvePushStatus(
  configured: boolean,
  supported: boolean,
  permission: NotificationPermission,
  locallyDisabled: boolean,
): PushNotificationStatus {
  if (!configured) return 'unconfigured';
  if (!supported) return 'unsupported';
  if (permission === 'denied') return 'denied';
  if (locallyDisabled) return 'disabled';
  return permission === 'granted' ? 'checking' : 'default';
}
