// Typed client for the FastAPI backend. Every call goes to a relative /api/... URL:
// in development the Vite proxy forwards it, in Docker nginx does (same origin).
import type {
  ApiErrorBody,
  LearningPathResponse,
  NeighbourhoodResponse,
  OccupationSearchResponse,
  RelatedSkillsResponse,
  RelatedSource,
  SkillGapRequest,
  SkillGapResponse,
  SkillSearchResponse,
} from '../types';

const BASE = '/api/v1';

/** One error type for everything that can go wrong, so the UI can show `message`. */
export class ApiError extends Error {
  readonly status: number; // HTTP status, or 0 when the server could not be reached
  readonly fields: string[]; // invalid fields for a 422, e.g. ["query.depth"]

  constructor(status: number, message: string, fields: string[] = []) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.fields = fields;
  }
}

/** ESCO URIs contain ':' and '/', so they must be encoded to fit in one path segment. */
export function encodeUri(uri: string): string {
  return encodeURIComponent(uri);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE}${path}`, init);
  } catch {
    throw new ApiError(0, 'Cannot reach the API. Is the backend running?');
  }
  if (!response.ok) {
    // The backend always answers {"detail", "status_code"} (+ "errors" for 422).
    // If the body is not that JSON (e.g. a proxy error page), fall back to the status.
    let body: Partial<ApiErrorBody> = {};
    try {
      body = (await response.json()) as Partial<ApiErrorBody>;
    } catch {
      // not JSON
    }
    const fields = body.errors?.map((e) => e.field) ?? [];
    throw new ApiError(
      response.status,
      body.detail ?? `Request failed (${response.status})`,
      fields,
    );
  }
  return (await response.json()) as T;
}

function post<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
}

export function searchSkills(q: string, limit = 10): Promise<SkillSearchResponse> {
  const params = new URLSearchParams({ q, limit: String(limit) });
  return request(`/skills/search?${params}`);
}

export function getRelatedSkills(
  uri: string,
  source: RelatedSource,
  depth: number,
  limit = 50,
): Promise<RelatedSkillsResponse> {
  const params = new URLSearchParams({ source, depth: String(depth), limit: String(limit) });
  return request(`/skills/${encodeUri(uri)}/related?${params}`);
}

export function getNeighbourhood(
  uri: string,
  depth: number,
  limit: number,
): Promise<NeighbourhoodResponse> {
  const params = new URLSearchParams({ depth: String(depth), limit: String(limit) });
  return request(`/skills/${encodeUri(uri)}/neighbourhood?${params}`);
}

// --- Used from Phase 9 ------------------------------------------------------------------
export function searchOccupations(q: string, limit = 10): Promise<OccupationSearchResponse> {
  const params = new URLSearchParams({ q, limit: String(limit) });
  return request(`/occupations/search?${params}`);
}

export function getSkillGap(body: SkillGapRequest): Promise<SkillGapResponse> {
  return post('/skill-gap', body);
}

export function getLearningPath(body: SkillGapRequest): Promise<LearningPathResponse> {
  return post('/learning-path', body);
}
