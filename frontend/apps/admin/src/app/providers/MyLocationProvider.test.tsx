import { act, renderHook } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { MyLocationProvider } from '@/app/providers/MyLocationProvider';
import { useMyLocationContext } from '@/contexts/MyLocationContext';

const originalGeolocationDescriptor = Object.getOwnPropertyDescriptor(navigator, 'geolocation');

afterEach(() => {
  if (originalGeolocationDescriptor) {
    Object.defineProperty(navigator, 'geolocation', originalGeolocationDescriptor);
  } else {
    Reflect.deleteProperty(navigator, 'geolocation');
  }
  vi.restoreAllMocks();
});

describe('MyLocationProvider', () => {
  it('stores the browser position after the user requests it', () => {
    const getCurrentPosition = vi.fn<Geolocation['getCurrentPosition']>((success) => {
      success({
        coords: { latitude: 33.5138, longitude: 36.2765 },
      } as GeolocationPosition);
    });
    Object.defineProperty(navigator, 'geolocation', {
      configurable: true,
      value: { getCurrentPosition },
    });

    const { result } = renderHook(() => useMyLocationContext(), {
      wrapper: MyLocationProvider,
    });
    act(() => result.current.requestLocation());

    expect(result.current.location).toEqual({ latitude: 33.5138, longitude: 36.2765 });
    expect(result.current.permissionState).toBe('granted');
    expect(result.current.error).toBeNull();
    expect(getCurrentPosition).toHaveBeenCalledOnce();
  });

  it('exposes a permission error without storing a location', () => {
    const getCurrentPosition = vi.fn<Geolocation['getCurrentPosition']>((_success, failure) => {
      failure?.({
        code: 1,
        PERMISSION_DENIED: 1,
        POSITION_UNAVAILABLE: 2,
        TIMEOUT: 3,
      } as GeolocationPositionError);
    });
    Object.defineProperty(navigator, 'geolocation', {
      configurable: true,
      value: { getCurrentPosition },
    });

    const { result } = renderHook(() => useMyLocationContext(), {
      wrapper: MyLocationProvider,
    });
    act(() => result.current.requestLocation());

    expect(result.current.location).toBeNull();
    expect(result.current.permissionState).toBe('denied');
    expect(result.current.error).toBe('permissionDenied');
  });

  it('updates the location while watching and stops the browser watcher', () => {
    let pushPosition: PositionCallback | undefined;
    const watchPosition = vi.fn<Geolocation['watchPosition']>((success) => {
      pushPosition = success;
      return 73;
    });
    const clearWatch = vi.fn<Geolocation['clearWatch']>();
    Object.defineProperty(navigator, 'geolocation', {
      configurable: true,
      value: { getCurrentPosition: vi.fn(), watchPosition, clearWatch },
    });

    const { result } = renderHook(() => useMyLocationContext(), {
      wrapper: MyLocationProvider,
    });
    act(() => result.current.startWatching());

    expect(result.current.isWatching).toBe(true);
    expect(watchPosition).toHaveBeenCalledOnce();

    act(() => {
      pushPosition?.({
        coords: { latitude: 33.51, longitude: 36.27 },
      } as GeolocationPosition);
      pushPosition?.({
        coords: { latitude: 33.52, longitude: 36.28 },
      } as GeolocationPosition);
    });

    expect(result.current.location).toEqual({ latitude: 33.52, longitude: 36.28 });
    expect(result.current.permissionState).toBe('granted');

    act(() => result.current.stopWatching());

    expect(clearWatch).toHaveBeenCalledWith(73);
    expect(result.current.isWatching).toBe(false);
  });

  it('clears the active watcher when the provider unmounts', () => {
    const watchPosition = vi.fn<Geolocation['watchPosition']>(() => 91);
    const clearWatch = vi.fn<Geolocation['clearWatch']>();
    Object.defineProperty(navigator, 'geolocation', {
      configurable: true,
      value: { getCurrentPosition: vi.fn(), watchPosition, clearWatch },
    });

    const { result, unmount } = renderHook(() => useMyLocationContext(), {
      wrapper: MyLocationProvider,
    });
    act(() => result.current.startWatching());
    unmount();

    expect(clearWatch).toHaveBeenCalledWith(91);
  });
});
