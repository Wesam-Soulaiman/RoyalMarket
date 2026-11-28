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
});
