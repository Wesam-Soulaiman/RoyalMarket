import { describe, expect, it } from 'vitest';

import { googleMapsDirectionsUrl, parseMapPoint } from '@/components/maps/mapUtils';

describe('mapUtils', () => {
  it('parses valid coordinates without losing decimal precision', () => {
    expect(parseMapPoint('33.513807', '36.276528')).toEqual([33.513807, 36.276528]);
  });

  it('rejects invalid or out-of-range coordinates', () => {
    expect(parseMapPoint('91', '36.2')).toBeNull();
    expect(parseMapPoint('33.5', '-181')).toBeNull();
    expect(parseMapPoint('not-a-number', '36.2')).toBeNull();
  });

  it('builds a Google Maps navigation link for the selected point', () => {
    expect(googleMapsDirectionsUrl([33.513807, 36.276528])).toBe(
      'https://www.google.com/maps/dir/?api=1&destination=33.513807%2C36.276528',
    );
  });
});
