import { useEffect, useState } from 'react';
import { getRelatedSkills } from '../api/client';
import type { RelatedSkill, RelatedSource, SkillBase } from '../types';
import { ErrorMessage } from './ErrorMessage';

interface Props {
  center: SkillBase;
  onNavigate: (skill: SkillBase) => void;
}

const SOURCES: { value: RelatedSource; label: string }[] = [
  { value: 'both', label: 'both' },
  { value: 'esco', label: 'ESCO relations' },
  { value: 'cooccurrence', label: 'co-occurrence' },
];

/** List of GET /api/v1/skills/{uri}/related with the three sources (ADR-004, section 6.1). */
export function RelatedSkills({ center, onNavigate }: Props) {
  const [source, setSource] = useState<RelatedSource>('both');
  const [depth, setDepth] = useState(2);
  const [items, setItems] = useState<RelatedSkill[]>([]);
  const [error, setError] = useState<unknown>(null);
  const [reload, setReload] = useState(0);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getRelatedSkills(center.uri, source, depth, 50)
      .then((data) => {
        if (!cancelled) {
          setItems(data.relatedSkills);
          setError(null);
        }
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [center.uri, source, depth, reload]);

  return (
    <section className="panel">
      <div className="panel-header">
        <h2>Related skills</h2>
        <label>
          source{' '}
          <select value={source} onChange={(e) => setSource(e.target.value as RelatedSource)}>
            {SOURCES.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
        </label>
        {source !== 'cooccurrence' && (
          <label>
            ESCO hops{' '}
            <select value={depth} onChange={(e) => setDepth(Number(e.target.value))}>
              {[1, 2, 3, 4].map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </select>
          </label>
        )}
        {loading && <span className="muted">loading…</span>}
      </div>
      {error !== null && <ErrorMessage error={error} onRetry={() => setReload((n) => n + 1)} />}
      {!loading && error === null && (
        <p className="muted">
          {items.length} result{items.length === 1 ? '' : 's'}
          {items.length === 50 ? ' (first 50)' : ''}.
          {items.length === 0 &&
            source !== 'esco' &&
            ' Very generic skills get no co-occurrence (Jaccard < 0.2).'}
          {items.length === 0 && source === 'esco' && ' Most skills have no ESCO relation.'}
        </p>
      )}
      <ol className="related">
        {items.map((item) => (
          <li key={item.uri}>
            <button type="button" onClick={() => onNavigate(item)}>
              {item.preferredLabel}
            </button>{' '}
            <span className={`badge badge-${item.source}`}>{item.source}</span>
            {item.distance !== null && <span className="muted"> · {item.distance} hop(s)</span>}
            {item.jaccard !== null && (
              <span className="muted">
                {' '}
                · Jaccard {item.jaccard.toFixed(3)} ({item.sharedOccupations} shared occupations)
              </span>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}
