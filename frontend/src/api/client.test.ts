// Unit tests for the API client. `fetch` is replaced by a fake, so no backend is needed.
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, getNeighbourhood, getRelatedSkills, searchSkills } from './client';

const PYTHON = 'http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d';

function fakeFetch(status: number, body: unknown) {
  const fetchMock = vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(body),
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe('API client', () => {
  it('builds the search URL with query parameters', async () => {
    const fetchMock = fakeFetch(200, { query: 'python', results: [], count: 0 });
    await searchSkills('python', 5);
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/skills/search?q=python&limit=5', undefined);
  });

  it('URL-encodes the skill URI as ONE path segment', async () => {
    const fetchMock = fakeFetch(200, { nodes: [], edges: [] });
    await getNeighbourhood(PYTHON, 1, 30);
    const url = fetchMock.mock.calls[0][0] as string;
    expect(url).toBe(
      '/api/v1/skills/http%3A%2F%2Fdata.europa.eu%2Fesco%2Fskill%2Fccd0a1d9-afda-43d9-b901-96344886e14d/neighbourhood?depth=1&limit=30',
    );
  });

  it('passes source, depth and limit for related skills', async () => {
    const fetchMock = fakeFetch(200, { relatedSkills: [] });
    await getRelatedSkills(PYTHON, 'cooccurrence', 2, 20);
    expect(fetchMock.mock.calls[0][0]).toContain('/related?source=cooccurrence&depth=2&limit=20');
  });

  it('turns the backend error format into an ApiError with the invalid fields', async () => {
    fakeFetch(422, {
      detail: 'Invalid request: query.depth: Input should be less than or equal to 4',
      status_code: 422,
      errors: [{ field: 'query.depth', message: 'Input should be less than or equal to 4' }],
    });
    const error = await getRelatedSkills(PYTHON, 'esco', 9).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 422, fields: ['query.depth'] });
    expect((error as ApiError).message).toContain('less than or equal to 4');
  });

  it('falls back to the status when the error body is not JSON', async () => {
    vi.stubGlobal(
      'fetch',
      vi
        .fn()
        .mockResolvedValue({ ok: false, status: 502, json: () => Promise.reject(new Error()) }),
    );
    await expect(searchSkills('python')).rejects.toMatchObject({
      status: 502,
      message: 'Request failed (502)',
    });
  });

  it('reports an unreachable server as status 0', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
    await expect(searchSkills('python')).rejects.toMatchObject({ status: 0 });
  });
});
