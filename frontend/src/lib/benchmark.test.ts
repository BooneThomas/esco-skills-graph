import { describe, expect, it } from 'vitest';
import {
  compare,
  countWinners,
  describeRatio,
  parseCsv,
  queryLabel,
  range,
  winnerOf,
  type BenchRow,
} from './benchmark';

// Small, made-up input in the real CSV format (header from scripts/run_benchmark.py).
const CSV = `query,stratum,mode,database,n,median_ms,p95_ms,min_ms,max_ms,mean_ms
related_depth_2,low (1 rel.),warm,neo4j,300,6,7,5,9,6.1
related_depth_2,low (1 rel.),warm,postgres,300,3,4,2,5,3.1
cooccurrence,large (>=100 occ.),warm,postgres,300,25,30,20,40,25.5
cooccurrence,large (>=100 occ.),warm,neo4j,300,20,28,15,50,20.4
cooccurrence,small (2-4 occ.),warm,neo4j,300,4,5,3,6,4.1
cooccurrence,small (2-4 occ.),warm,postgres,300,4.1,5,3,6,4.2
cooccurrence,small (2-4 occ.),cold,neo4j,9,30,90,10,100,40
cooccurrence,small (2-4 occ.),cold,postgres,9,5,9,3,10,6
`;

describe('parseCsv', () => {
  it('reads every row and turns the statistics into numbers', () => {
    const rows = parseCsv(CSV);
    expect(rows).toHaveLength(8);
    expect(rows[0]).toEqual<BenchRow>({
      query: 'related_depth_2',
      stratum: 'low (1 rel.)',
      mode: 'warm',
      database: 'neo4j',
      n: 300,
      median_ms: 6,
      p95_ms: 7,
      min_ms: 5,
      max_ms: 9,
      mean_ms: 6.1,
    });
  });

  it('accepts Windows line endings', () => {
    expect(parseCsv(CSV.replace(/\n/g, '\r\n'))).toHaveLength(8);
  });
});

describe('compare', () => {
  const warm = compare(parseCsv(CSV), 'warm');

  it('pairs Neo4j and PostgreSQL per query and stratum, for one mode only', () => {
    expect(warm).toHaveLength(3);
    expect(compare(parseCsv(CSV), 'cold')).toHaveLength(1);
  });

  it('orders co-occurrence first, then by depth; strata from small to large', () => {
    expect(warm.map((c) => [c.query, c.stratum])).toEqual([
      ['cooccurrence', 'small (2-4 occ.)'],
      ['cooccurrence', 'large (>=100 occ.)'],
      ['related_depth_2', 'low (1 rel.)'],
    ]);
  });

  it('computes the ratio as PostgreSQL / Neo4j and the winner', () => {
    expect(warm.map((c) => [c.ratio, c.winner])).toEqual([
      [4.1 / 4, 'equal'], // within 5%
      [25 / 20, 'neo4j'],
      [3 / 6, 'postgres'],
    ]);
  });

  it('counts the winners', () => {
    expect(countWinners(warm)).toEqual({ neo4j: 1, postgres: 1, equal: 1 });
  });
});

describe('helpers', () => {
  it('uses a 5% band for "about equal"', () => {
    expect(winnerOf(1.04)).toBe('equal');
    expect(winnerOf(0.96)).toBe('equal');
    expect(winnerOf(1.06)).toBe('neo4j');
    expect(winnerOf(0.94)).toBe('postgres');
  });

  it('describes a ratio from the faster side', () => {
    expect(describeRatio(1.24)).toBe('Neo4j 1.24× faster');
    expect(describeRatio(0.5)).toBe('PostgreSQL 2.00× faster');
    expect(describeRatio(1.02)).toBe('about equal');
  });

  it('labels queries and computes ranges', () => {
    expect(queryLabel('related_depth_3')).toBe('RELATED_TO depth 3');
    expect(queryLabel('cooccurrence')).toBe('co-occurrence');
    expect(range([3, 1, 2])).toEqual([1, 3]);
    expect(range([])).toBeNull();
  });
});
