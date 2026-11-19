// Pure formatting helpers for the skill gap and learning path (tested in format.test.ts).
import type { Proximity } from '../types';

/** "12.5%" — or a clear text when there is nothing to cover (backend sends null, ADR-007). */
export function formatPercentage(value: number | null): string {
  return value === null ? 'n/a (none required)' : `${value.toFixed(1)}%`;
}

/** Short text for the proximity tier of a learning-path item (ADR-008). */
export function formatProximity(p: Proximity): string {
  switch (p.source) {
    case 'esco':
      return `ESCO: ${p.hops} hop${p.hops === 1 ? '' : 's'}`;
    case 'cooccurrence':
      return `co-occurrence: Jaccard ${p.jaccard?.toFixed(3)} (${p.sharedOccupations} shared occupations)`;
    default:
      return 'no connection found';
  }
}
