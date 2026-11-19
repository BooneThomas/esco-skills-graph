// Tests for the Phase 9 helpers: error texts, the "my skills" list, formatting.
import { describe, expect, it } from 'vitest';
import { ApiError } from '../api/client';
import { describeError } from './errors';
import { formatPercentage, formatProximity } from './format';
import { addSkill, removeSkill } from './profile';

describe('describeError', () => {
  it('explains a 404 with the backend message', () => {
    const text = describeError(new ApiError(404, "Occupation with URI 'x' not found"));
    expect(text).toEqual({
      title: 'Not found',
      detail: "Occupation with URI 'x' not found",
      retry: false,
    });
  });

  it('lists the invalid fields of a 422', () => {
    const text = describeError(
      new ApiError(422, 'Invalid request: body.occupationUri: ...', ['body.occupationUri']),
    );
    expect(text.title).toBe('Invalid input');
    expect(text.detail).toContain('Check: body.occupationUri.');
    expect(text.retry).toBe(false);
  });

  it('offers a retry for a 503 (database down)', () => {
    expect(describeError(new ApiError(503, 'Database unavailable'))).toMatchObject({
      title: 'Database unavailable',
      retry: true,
    });
  });

  it('offers a retry when the API cannot be reached', () => {
    expect(describeError(new ApiError(0, 'Cannot reach the API'))).toMatchObject({
      title: 'API not reachable',
      retry: true,
    });
  });

  it.each([502, 504])(
    'explains proxy error %i (API container down) as "not reachable"',
    (status) => {
      // measured with the api container stopped: nginx answered 504 (Phase 9); since the
      // nginx DNS resolver (Phase 11) it answers 502 "api could not be resolved"
      expect(describeError(new ApiError(status, `Request failed (${status})`))).toMatchObject({
        title: 'API not reachable',
        retry: true,
      });
    },
  );

  it('handles errors that are not ApiErrors', () => {
    expect(describeError(new Error('boom')).title).toBe('Unexpected error');
  });
});

describe('my skills list', () => {
  const a = { uri: 'u:a', preferredLabel: 'A' };
  const b = { uri: 'u:b', preferredLabel: 'B' };

  it('adds at the end and never twice', () => {
    expect(addSkill(addSkill([a], b), a)).toEqual([a, b]);
  });

  it('returns a NEW array (React needs that to see the change)', () => {
    const list = [a];
    expect(addSkill(list, b)).not.toBe(list);
  });

  it('removes by URI', () => {
    expect(removeSkill([a, b], 'u:a')).toEqual([b]);
  });
});

describe('formatting', () => {
  it('formats percentages and the null case', () => {
    expect(formatPercentage(12.5)).toBe('12.5%');
    expect(formatPercentage(0)).toBe('0.0%');
    expect(formatPercentage(null)).toBe('n/a (none required)');
  });

  it('formats every proximity tier', () => {
    expect(
      formatProximity({ source: 'esco', hops: 2, jaccard: null, sharedOccupations: null }),
    ).toBe('ESCO: 2 hops');
    expect(
      formatProximity({ source: 'esco', hops: 1, jaccard: null, sharedOccupations: null }),
    ).toBe('ESCO: 1 hop');
    expect(
      formatProximity({
        source: 'cooccurrence',
        hops: null,
        jaccard: 0.306,
        sharedOccupations: 19,
      }),
    ).toBe('co-occurrence: Jaccard 0.306 (19 shared occupations)');
    expect(
      formatProximity({ source: 'none', hops: null, jaccard: null, sharedOccupations: null }),
    ).toBe('no connection found');
  });
});
