import { createContext, useContext } from 'react';

export interface MyLocation {
  latitude: number;
  longitude: number;
}

export type MyLocationPermissionState = PermissionState | 'unsupported' | 'unknown';
export type MyLocationError =
  'notSupported' | 'permissionDenied' | 'positionUnavailable' | 'timeout' | 'unknown';

export interface MyLocationContextValue {
  location: MyLocation | null;
  isLoading: boolean;
  isWatching: boolean;
  error: MyLocationError | null;
  isSupported: boolean;
  permissionState: MyLocationPermissionState;
  requestLocation: () => void;
  startWatching: () => void;
  stopWatching: () => void;
  clearLocationError: () => void;
}

export const MyLocationContext = createContext<MyLocationContextValue | null>(null);

export function useMyLocationContext(): MyLocationContextValue {
  const context = useContext(MyLocationContext);
  if (!context) throw new Error('useMyLocationContext must be used within MyLocationProvider');
  return context;
}
