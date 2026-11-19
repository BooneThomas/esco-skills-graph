// Stable (module-level) search functions for <SearchBox>. Defined here, not inline in a
// component, so their identity never changes and the search effect does not re-run.
import type { OccupationSummary, SkillSummary } from '../types';
import { searchOccupations, searchSkills } from './client';

export const findSkills = (q: string): Promise<SkillSummary[]> =>
  searchSkills(q, 10).then((r) => r.results);

export const findOccupations = (q: string): Promise<OccupationSummary[]> =>
  searchOccupations(q, 10).then((r) => r.results);
