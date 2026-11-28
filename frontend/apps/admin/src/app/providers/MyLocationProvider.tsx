import { useCallback, useEffect, useMemo, useState, type PropsWithChildren } from 'react';

import {
  MyLocationContext,
  type MyLocation,
  type MyLocationError,
  type MyLocationPermissionState,
} from '@/contexts/MyLocationContext';

function getGeolocationError(error: GeolocationPositionError): MyLocationError {
  switch (error.code) {
    case error.PERMISSION_DENIED:
      return 'permissionDenied';
    case error.POSITION_UNAVAILABLE:
      return 'positionUnavailable';
    case error.TIMEOUT:
      return 'timeout';
    default:
      return 'unknown';
  }
}

export function MyLocationProvider({ children }: PropsWithChildren) {
  const isSupported =
    typeof navigator !== 'undefined' && typeof navigator.geolocation !== 'undefined';
  const [location, setLocation] = useState<MyLocation | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<MyLocationError | null>(null);
  const [permissionState, setPermissionState] = useState<MyLocationPermissionState>(() =>
    isSupported ? 'unknown' : 'unsupported',
  );

  const clearLocationError = useCallback(() => setError(null), []);

  const requestLocation = useCallback(() => {
    if (!isSupported) {
      setError('notSupported');
      setPermissionState('unsupported');
      return;
    }

    setIsLoading(true);
    setError(null);
    navigator.geolocation.getCurrentPosition(
      (position) => {
        setLocation({
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
        });
        setIsLoading(false);
        setPermissionState('granted');
      },
      (geolocationError) => {
        setIsLoading(false);
        setError(getGeolocationError(geolocationError));
        if (geolocationError.code === geolocationError.PERMISSION_DENIED) {
          setPermissionState('denied');
        }
      },
      {
        enableHighAccuracy: true,
        timeout: 10_000,
        maximumAge: 30_000,
      },
    );
  }, [isSupported]);

  useEffect(() => {
    if (!isSupported || !('permissions' in navigator)) return undefined;

    let active = true;
    let status: PermissionStatus | null = null;
    void navigator.permissions
      .query({ name: 'geolocation' })
      .then((permissionStatus) => {
        if (!active) return;
        status = permissionStatus;
        setPermissionState(permissionStatus.state);
        permissionStatus.onchange = () => setPermissionState(permissionStatus.state);
      })
      .catch(() => undefined);

    return () => {
      active = false;
      if (status) status.onchange = null;
    };
  }, [isSupported]);

  const value = useMemo(
    () => ({
      location,
      isLoading,
      error,
      isSupported,
      permissionState,
      requestLocation,
      clearLocationError,
    }),
    [clearLocationError, error, isLoading, isSupported, location, permissionState, requestLocation],
  );

  return <MyLocationContext.Provider value={value}>{children}</MyLocationContext.Provider>;
}
