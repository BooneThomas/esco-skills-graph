import {
  abExecuteQueryRows,
  abSessionRunRows,
  phase6Metadata as meta,
  phase6Rows,
} from '../data/benchmarkData';
import {
  compare,
  countWinners,
  describeRatio,
  EQUAL_BAND,
  queryLabel,
  range,
  type Comparison,
} from '../lib/benchmark';

const warm = compare(phase6Rows, 'warm');
const cold = compare(phase6Rows, 'cold');
const abBefore = compare(abExecuteQueryRows, 'warm');
const abAfter = compare(abSessionRunRows, 'warm');

const ms = (value: number) => value.toFixed(2);

/** Two horizontal bars (Neo4j, PostgreSQL), scaled to the slowest median of the table. */
function Bars({ c, max }: { c: Comparison; max: number }) {
  return (
    <div className="bench-bars" aria-hidden="true">
      <div className="bench-bar neo" style={{ width: `${(c.neo4j.median_ms / max) * 100}%` }} />
      <div className="bench-bar pg" style={{ width: `${(c.postgres.median_ms / max) * 100}%` }} />
    </div>
  );
}

function ComparisonTable({ rows, showBars }: { rows: Comparison[]; showBars: boolean }) {
  const max = Math.max(...rows.flatMap((c) => [c.neo4j.median_ms, c.postgres.median_ms]));
  return (
    <div className="table-wrap">
      <table className="bench">
        <thead>
          <tr>
            <th>Query</th>
            <th>Skill size</th>
            <th>n</th>
            <th>Neo4j median / p95 (ms)</th>
            <th>PostgreSQL median / p95 (ms)</th>
            <th>Result</th>
            {showBars && <th>Medians (blue = Neo4j, grey = PostgreSQL)</th>}
          </tr>
        </thead>
        <tbody>
          {rows.map((c) => (
            <tr key={`${c.query}|${c.stratum}`} className={`win-${c.winner}`}>
              <td>{queryLabel(c.query)}</td>
              <td>{c.stratum}</td>
              <td>{c.neo4j.n}</td>
              <td>
                {ms(c.neo4j.median_ms)} / {ms(c.neo4j.p95_ms)}
              </td>
              <td>
                {ms(c.postgres.median_ms)} / {ms(c.postgres.p95_ms)}
              </td>
              <td className="bench-result">{describeRatio(c.ratio)}</td>
              {showBars && (
                <td className="bars-cell">
                  <Bars c={c} max={max} />
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Summary() {
  const wins = countWinners(warm);
  const neoWins = warm.filter((c) => c.winner === 'neo4j');
  const related = warm.filter((c) => c.query !== 'cooccurrence');
  const relatedPgFactor = range(related.map((c) => 1 / c.ratio));
  return (
    <ul>
      <li>
        Warm, {warm.length} comparisons: Neo4j faster in <strong>{wins.neo4j}</strong>, PostgreSQL
        faster in <strong>{wins.postgres}</strong>, about equal (within{' '}
        {(EQUAL_BAND * 100).toFixed(0)}%) in <strong>{wins.equal}</strong>.
      </li>
      <li>
        Neo4j wins:{' '}
        {neoWins.length === 0
          ? 'none'
          : neoWins
              .map((c) => `${queryLabel(c.query)}, ${c.stratum} (${describeRatio(c.ratio)})`)
              .join('; ')}
        .
      </li>
      {relatedPgFactor && (
        <li>
          RELATED_TO depth 1–4: PostgreSQL / Neo4j speed factor {relatedPgFactor[0].toFixed(2)}–
          {relatedPgFactor[1].toFixed(2)} (above 1 = PostgreSQL faster).
        </li>
      )}
    </ul>
  );
}

/** How much faster or slower PostgreSQL itself was in the A/B session than in Phase 6. */
function sessionDrift(): [number, number] | null {
  const ratios = abAfter.flatMap((c) => {
    const p6 = warm.find((w) => w.query === c.query && w.stratum === c.stratum);
    return p6 ? [c.postgres.median_ms / p6.postgres.median_ms] : [];
  });
  return range(ratios);
}

function AbTable() {
  return (
    <div className="table-wrap">
      <table className="bench">
        <thead>
          <tr>
            <th>Query</th>
            <th>Skill size</th>
            <th>Run 1: Neo4j execute_query</th>
            <th>Run 1: PostgreSQL</th>
            <th>Run 2: Neo4j session.run</th>
            <th>Run 2: PostgreSQL</th>
            <th>Run 2 result</th>
          </tr>
        </thead>
        <tbody>
          {abAfter.map((after) => {
            const before = abBefore.find(
              (b) => b.query === after.query && b.stratum === after.stratum,
            );
            return (
              <tr key={`${after.query}|${after.stratum}`} className={`win-${after.winner}`}>
                <td>{queryLabel(after.query)}</td>
                <td>{after.stratum}</td>
                <td>{before ? ms(before.neo4j.median_ms) : '–'}</td>
                <td>{before ? ms(before.postgres.median_ms) : '–'}</td>
                <td>{ms(after.neo4j.median_ms)}</td>
                <td>{ms(after.postgres.median_ms)}</td>
                <td className="bench-result">{describeRatio(after.ratio)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

/** Phase 10 tab: Neo4j vs PostgreSQL, straight from benchmark/results/ (ADR-009, ADR-015). */
export function BenchmarkResults() {
  const drift = sessionDrift();
  return (
    <div>
      <section className="panel">
        <h2>What was measured</h2>
        <p>
          The same ESCO {meta.esco_version} data in Neo4j {meta.neo4j_version} and PostgreSQL{' '}
          {meta.postgres_version}, with identical query results checked before measuring.
          Co-occurrence (shared occupations, Jaccard ≥ {meta.thresholds.min_jaccard}, ≥{' '}
          {meta.thresholds.min_shared} shared) and the ESCO RELATED_TO traversal at depth 1–4.{' '}
          {meta.skills_per_stratum} skills per size class (seed {meta.seed}). Warm:{' '}
          {meta.warmup_runs} discarded + {meta.measured_runs} measured runs per database and skill.
          Cold: first run after a container restart, {meta.cold_rounds} rounds. Timing:{' '}
          {meta.timing}. Run of {meta.timestamp_utc} (UTC), Neo4j driver call: execute_query.
        </p>
        <h3>Key results (computed from the data)</h3>
        <Summary />
        <p>
          <strong>Conclusion (ADR-009):</strong> Neo4j wins where the work per query grows with the
          neighbourhood (co-occurrence for skills required by many occupations). On the sparse ESCO
          RELATED_TO graph PostgreSQL is faster at every depth, mostly because of a lower fixed cost
          per query. At this data size both are fast enough; Neo4j was chosen for how simply it
          expresses these queries, not because it is always faster.
        </p>
      </section>

      <section className="panel">
        <h2>Warm results (median and p95)</h2>
        <ComparisonTable rows={warm} showBars />
      </section>

      <section className="panel">
        <h2>Cold results (first query after a restart)</h2>
        <p className="muted">
          Only {meta.cold_rounds} rounds × {meta.skills_per_stratum} skills per row (n ={' '}
          {cold[0]?.neo4j.n}): the p95 is close to the maximum. Neo4j pays for JVM warm-up and query
          planning on its first queries.
        </p>
        <ComparisonTable rows={cold} showBars={false} />
      </section>

      <section className="panel">
        <h2>After Phase 7: auto-commit reads (A/B, two runs back to back)</h2>
        <p className="muted">
          The API switched from <code>execute_query</code> to <code>session.run</code> (ADR-011).
          Both runs were made in one session, minutes apart.{' '}
          <strong>Absolute times differ per session</strong> (BENCHMARK.md §9): compared with the
          Phase 6 run, PostgreSQL — which did not change — took{' '}
          {drift
            ? `${(drift[0] * 100).toFixed(0)}–${(drift[1] * 100).toFixed(0)}% of its Phase 6 time`
            : 'a different time'}{' '}
          in this session. Compare columns within one run, not across sessions.
        </p>
        <AbTable />
      </section>

      <section className="panel">
        <h2>Limitations (ADR-009, BENCHMARK.md §7)</h2>
        <ul>
          <li>
            One laptop, Docker Desktop on Windows, one client, no concurrent requests; background
            load causes noise.
          </li>
          <li>
            Small dataset (ESCO {meta.esco_version}) and only {meta.skills_per_stratum} skills per
            size class: nothing can be concluded about larger or denser graphs.
          </li>
          <li>
            Default database settings; PostgreSQL uses text URIs as keys (integer keys would likely
            be faster).
          </li>
          <li>
            "Cold" is not fully cold: the operating-system file cache of the Docker VM survives a
            container restart.
          </li>
          <li>
            Client-side times include the different drivers and protocols (Bolt vs the PostgreSQL
            protocol).
          </li>
        </ul>
        <p className="muted">
          Full method and analysis: docs/BENCHMARK.md and docs/decisions/ADR-009 in the repository.
        </p>
      </section>
    </div>
  );
}
