import { useCallback, useEffect, useMemo, useRef, useState, type PropsWithChildren } from 'react';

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
  const [isWatching, setIsWatching] = useState(false);
  const [error, setError] = useState<MyLocationError | null>(null);
  const watchIdRef = useRef<number | null>(null);
  const [permissionState, setPermissionState] = useState<MyLocationPermissionState>(() =>
    isSupported ? 'unknown' : 'unsupported',
  );

  const clearLocationError = useCallback(() => setError(null), []);

  const storePosition = useCallback((position: GeolocationPosition) => {
    setLocation({
      latitude: position.coords.latitude,
      longitude: position.coords.longitude,
    });
    setIsLoading(false);
    setPermissionState('granted');
  }, []);

  const storeError = useCallback((geolocationError: GeolocationPositionError) => {
    setIsLoading(false);
    setError(getGeolocationError(geolocationError));
    if (geolocationError.code === geolocationError.PERMISSION_DENIED) {
      setPermissionState('denied');
    }
  }, []);

  const requestLocation = useCallback(() => {
    if (!isSupported) {
      setError('notSupported');
      setPermissionState('unsupported');
      return;
    }

    setIsLoading(true);
    setError(null);
    navigator.geolocation.getCurrentPosition(storePosition, storeError, {
      enableHighAccuracy: true,
      timeout: 10_000,
      maximumAge: 30_000,
    });
  }, [isSupported, storeError, storePosition]);

  const stopWatching = useCallback(() => {
    if (watchIdRef.current !== null && isSupported) {
      navigator.geolocation.clearWatch(watchIdRef.current);
    }
    watchIdRef.current = null;
    setIsWatching(false);
    setIsLoading(false);
  }, [isSupported]);

  const startWatching = useCallback(() => {
    if (!isSupported) {
      setError('notSupported');
      setPermissionState('unsupported');
      return;
    }
    if (watchIdRef.current !== null) return;

    setIsLoading(true);
    setError(null);
    try {
      watchIdRef.current = navigator.geolocation.watchPosition(
        storePosition,
        (geolocationError) => {
          if (watchIdRef.current !== null) {
            navigator.geolocation.clearWatch(watchIdRef.current);
            watchIdRef.current = null;
          }
          setIsWatching(false);
          storeError(geolocationError);
        },
        {
          enableHighAccuracy: true,
          timeout: 10_000,
          maximumAge: 5_000,
        },
      );
      setIsWatching(true);
    } catch {
      watchIdRef.current = null;
      setIsWatching(false);
      setIsLoading(false);
      setError('unknown');
    }
  }, [isSupported, storeError, storePosition]);

  useEffect(
    () => () => {
      if (watchIdRef.current !== null && isSupported) {
        navigator.geolocation.clearWatch(watchIdRef.current);
        watchIdRef.current = null;
      }
    },
    [isSupported],
  );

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
      isWatching,
      error,
      isSupported,
      permissionState,
      requestLocation,
      startWatching,
      stopWatching,
      clearLocationError,
    }),
    [
      clearLocationError,
      error,
      isLoading,
      isSupported,
      isWatching,
      location,
      permissionState,
      requestLocation,
      startWatching,
      stopWatching,
    ],
  );

  return <MyLocationContext.Provider value={value}>{children}</MyLocationContext.Provider>;
}
