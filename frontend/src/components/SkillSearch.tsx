import { useEffect, useState } from 'react';
import { ApiError, searchSkills } from '../api/client';
import { useDebouncedValue } from '../hooks/useDebouncedValue';
import type { SkillBase, SkillSummary } from '../types';

interface Props {
  onSelect: (skill: SkillBase) => void;
}

const MIN_CHARS = 2; // same minimum as the API (otherwise it answers 422)

/** Search-as-you-type for skills (GET /api/v1/skills/search) with a result list. */
export function SkillSearch({ onSelect }: Props) {
  const [text, setText] = useState('');
  const query = useDebouncedValue(text.trim(), 250);
  const [results, setResults] = useState<SkillSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (query.length < MIN_CHARS) {
      setResults([]);
      return;
    }
    // `cancelled` protects against a race: if the user types on, an older, slower
    // response must not overwrite the results of the newer query.
    let cancelled = false;
    setLoading(true);
    searchSkills(query, 10)
      .then((data) => {
        if (!cancelled) {
          setResults(data.results);
          setError(null);
        }
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(e instanceof ApiError ? e.message : 'Search failed');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [query]);

  function choose(skill: SkillSummary) {
    onSelect({ uri: skill.uri, preferredLabel: skill.preferredLabel });
    setText('');
    setResults([]);
  }

  return (
    <div className="search">
      <input
        type="search"
        placeholder="Search a skill, e.g. python"
        value={text}
        onChange={(e) => setText(e.target.value)}
        aria-label="Search a skill"
      />
      {loading && <span className="muted"> searching…</span>}
      {error && <p className="error">{error}</p>}
      {query.length >= MIN_CHARS && !loading && !error && results.length === 0 && (
        <p className="muted">No skills found for “{query}”.</p>
      )}
      {results.length > 0 && (
        <ul className="search-results">
          {results.map((skill) => (
            <li key={skill.uri}>
              <button type="button" onClick={() => choose(skill)}>
                {skill.preferredLabel}
                <span className="muted"> · {skill.skillType ?? 'unknown type'}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
