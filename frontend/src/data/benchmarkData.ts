// The benchmark results, taken from the committed result files at BUILD time (ADR-015).
// No API call and no numbers typed by hand: re-run the benchmark, rebuild the frontend.
//
// - Phase 6 run (ADR-009): only `metadata` and `summary` are imported by name, so Vite
//   leaves the large `per_skill` raw samples (most of the 264 kB file) out of the bundle.
// - Phase 7 A/B run (ADR-011, BENCHMARK.md §9): two summary CSVs, imported as text.
import { metadata, summary } from '../../../benchmark/results/benchmark_results.json';
import abExecuteQueryCsv from '../../../benchmark/results/phase7_ab_execute_query.csv?raw';
import abSessionRunCsv from '../../../benchmark/results/phase7_ab_session_run.csv?raw';
import { parseCsv, type BenchRow } from '../lib/benchmark';

export const phase6Metadata = metadata;

// The JSON rows have the same fields as the CSV rows (plus result_rows).
export const phase6Rows: BenchRow[] = summary;

export const abExecuteQueryRows: BenchRow[] = parseCsv(abExecuteQueryCsv);
export const abSessionRunRows: BenchRow[] = parseCsv(abSessionRunCsv);
