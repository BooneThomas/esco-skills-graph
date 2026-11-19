// TypeScript interfaces that mirror the JSON of the FastAPI backend
// (backend/app/models/*.py, camelCase as in PROJECT_PLAN section 5).
// If the backend changes a field, `npm run typecheck` shows every place that breaks.

export interface SkillBase {
  uri: string;
  preferredLabel: string;
}

export interface SkillSummary extends SkillBase {
  skillType: string | null;
  reuseLevel: string | null;
}

export interface SkillSearchResponse {
  query: string;
  results: SkillSummary[];
  count: number;
}

export type RelatedSource = 'esco' | 'cooccurrence' | 'both';

export interface RelatedSkill extends SkillBase {
  source: RelatedSource; // "both" = found by both methods
  distance: number | null; // RELATED_TO hops (esco)
  jaccard: number | null; // co-occurrence score 0..1
  sharedOccupations: number | null;
}

export interface RelatedSkillsResponse {
  startSkill: SkillBase;
  source: RelatedSource;
  depth: number;
  relatedSkills: RelatedSkill[];
  count: number;
}

export interface GraphNode {
  id: string; // ESCO URI
  label: string;
  type: 'Skill' | 'Occupation';
  isCenter: boolean;
}

export interface GraphEdge {
  source: string;
  target: string;
  type: 'RELATED_TO' | 'REQUIRES_SKILL';
  relationType: 'essential' | 'optional' | null;
}

export interface NeighbourhoodResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

// --- Used from Phase 9 (skill gap & learning path tab) ---------------------------------
export interface OccupationSummary {
  uri: string;
  preferredLabel: string;
  iscoGroup: string | null;
}

export interface OccupationSearchResponse {
  query: string;
  results: OccupationSummary[];
  count: number;
}

export interface SkillGapRequest {
  occupationUri: string;
  currentSkillUris: string[];
}

export interface SkillsByRelation {
  essential: SkillBase[];
  optional: SkillBase[];
}

export interface CoverageStats {
  essentialTotal: number;
  essentialCovered: number;
  essentialPercentage: number | null; // null when the total is 0 (ADR-007)
  optionalTotal: number;
  optionalCovered: number;
  optionalPercentage: number | null;
}

export interface SkillGapResponse {
  occupation: SkillBase;
  coveredSkills: SkillsByRelation;
  missingSkills: SkillsByRelation;
  coverage: CoverageStats;
}

export interface Proximity {
  source: 'esco' | 'cooccurrence' | 'none';
  hops: number | null;
  jaccard: number | null;
  sharedOccupations: number | null;
}

export interface LearningPathItem {
  rank: number;
  skill: SkillBase;
  relationType: 'essential' | 'optional';
  proximity: Proximity;
  closestCurrentSkill: SkillBase | null;
  reason: string;
}

export interface LearningPathResponse {
  occupation: SkillBase;
  learningPath: LearningPathItem[];
  count: number;
}

// --- Errors (same shape for every status since Phase 7) ----------------------------------
export interface ApiErrorBody {
  detail: string;
  status_code: number;
  errors?: { field: string; message: string }[]; // only for 422
}
