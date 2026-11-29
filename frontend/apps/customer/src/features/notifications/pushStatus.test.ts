import { describe, expect, it } from 'vitest';

import { resolvePushStatus } from './pushStatus';

describe('resolvePushStatus', () => {
  it('reports missing configuration before browser capability', () => {
    expect(resolvePushStatus(false, false, 'default', false)).toBe('unconfigured');
  });

  it('does not treat an existing permission as an active registration', () => {
    expect(resolvePushStatus(true, true, 'granted', false)).toBe('checking');
  });

  it('respects an explicit local opt-out', () => {
    expect(resolvePushStatus(true, true, 'granted', true)).toBe('disabled');
  });

  it('reports a browser-level denial', () => {
    expect(resolvePushStatus(true, true, 'denied', false)).toBe('denied');
  });
});
