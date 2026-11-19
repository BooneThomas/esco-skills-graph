// Pure functions over the benchmark result rows (tested in benchmark.test.ts).
// No numbers are written here: everything comes from benchmark/results/ (ADR-015).

export interface BenchRow {
  query: string; // "cooccurrence" or "related_depth_N"
  stratum: string; // e.g. "large (>=100 occ.)"
  mode: string; // "warm" or "cold"
  database: string; // "neo4j" or "postgres"
  n: number;
  median_ms: number;
  p95_ms: number;
  min_ms: number;
  max_ms: number;
  mean_ms: number;
}

export type Winner = 'neo4j' | 'postgres' | 'equal';

export interface Comparison {
  query: string;
  stratum: string;
  neo4j: BenchRow;
  postgres: BenchRow;
  ratio: number; // PostgreSQL median / Neo4j median: > 1 means Neo4j is faster
  winner: Winner;
}

/** Medians within 5% of each other count as "about equal" (no winner). */
export const EQUAL_BAND = 0.05;

const NUMBER_FIELDS = ['n', 'median_ms', 'p95_ms', 'min_ms', 'max_ms', 'mean_ms'] as const;

/** Parse the summary CSV written by scripts/run_benchmark.py (no quoted fields in it). */
export function parseCsv(text: string): BenchRow[] {
  const [header, ...lines] = text.trim().split(/\r?\n/);
  const columns = header.split(',');
  return lines.map((line) => {
    const values = line.split(',');
    const record: Record<string, string> = {};
    columns.forEach((column, i) => (record[column] = values[i]));
    const row = { ...record } as unknown as BenchRow;
    for (const field of NUMBER_FIELDS) row[field] = Number(record[field]);
    return row;
  });
}

// Display order: co-occurrence first, then depth 1..4; strata from small to large.
const STRATUM_ORDER = ['small', 'low', 'medium', 'large', 'high'];

function queryRank(query: string): number {
  return query === 'cooccurrence' ? 0 : Number(query.replace('related_depth_', ''));
}

function stratumRank(stratum: string): number {
  const index = STRATUM_ORDER.findIndex((word) => stratum.startsWith(word));
  return index === -1 ? STRATUM_ORDER.length : index;
}

export function winnerOf(ratio: number): Winner {
  if (Math.abs(ratio - 1) < EQUAL_BAND) return 'equal';
  return ratio > 1 ? 'neo4j' : 'postgres';
}

/** Pair Neo4j and PostgreSQL rows of the same query, stratum and mode. */
export function compare(rows: BenchRow[], mode: string): Comparison[] {
  const neo = rows.filter((r) => r.mode === mode && r.database === 'neo4j');
  const result: Comparison[] = [];
  for (const n of neo) {
    const p = rows.find(
      (r) =>
        r.mode === mode &&
        r.database === 'postgres' &&
        r.query === n.query &&
        r.stratum === n.stratum,
    );
    if (!p) continue;
    const ratio = p.median_ms / n.median_ms;
    result.push({
      query: n.query,
      stratum: n.stratum,
      neo4j: n,
      postgres: p,
      ratio,
      winner: winnerOf(ratio),
    });
  }
  return result.sort(
    (a, b) =>
      queryRank(a.query) - queryRank(b.query) || stratumRank(a.stratum) - stratumRank(b.stratum),
  );
}

export function countWinners(comparisons: Comparison[]): Record<Winner, number> {
  const counts: Record<Winner, number> = { neo4j: 0, postgres: 0, equal: 0 };
  for (const c of comparisons) counts[c.winner] += 1;
  return counts;
}

/** [min, max] of a list of numbers, or null for an empty list. */
export function range(values: number[]): [number, number] | null {
  return values.length === 0 ? null : [Math.min(...values), Math.max(...values)];
}

/** "related_depth_2" -> "RELATED_TO depth 2"; "cooccurrence" -> "co-occurrence". */
export function queryLabel(query: string): string {
  return query === 'cooccurrence'
    ? 'co-occurrence'
    : query.replace('related_depth_', 'RELATED_TO depth ');
}

/** Ratio as a sentence part: 1.24 -> "Neo4j 1.24× faster", 0.51 -> "PostgreSQL 1.96× faster". */
export function describeRatio(ratio: number): string {
  if (winnerOf(ratio) === 'equal') return 'about equal';
  return ratio > 1
    ? `Neo4j ${ratio.toFixed(2)}× faster`
    : `PostgreSQL ${(1 / ratio).toFixed(2)}× faster`;
}
