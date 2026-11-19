import { useEffect, useState } from 'react';
import { useDebouncedValue } from '../hooks/useDebouncedValue';
import { ErrorMessage } from './ErrorMessage';

interface Props<T> {
  label: string;
  placeholder: string;
  /** Must be a STABLE function (defined at module level): it is an effect dependency. */
  search: (query: string) => Promise<T[]>;
  itemKey: (item: T) => string;
  itemLabel: (item: T) => string;
  itemHint?: (item: T) => string;
  onSelect: (item: T) => void;
}

const MIN_CHARS = 2; // same minimum as the API (otherwise it answers 422)

/**
 * Generic search-as-you-type box with a result list. Used for skills (Graph tab and
 * "my skills") and for occupations. Debounced (250 ms) and race-safe.
 */
export function SearchBox<T>(props: Props<T>) {
  const { label, placeholder, search, itemKey, itemLabel, itemHint, onSelect } = props;
  const [text, setText] = useState('');
  const query = useDebouncedValue(text.trim(), 250);
  const [results, setResults] = useState<T[]>([]);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (query.length < MIN_CHARS) {
      setResults([]);
      setError(null);
      return;
    }
    // If the user types on, an older, slower response must not overwrite newer results.
    let cancelled = false;
    setLoading(true);
    search(query)
      .then((items) => {
        if (!cancelled) {
          setResults(items);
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
  }, [query, search]);

  function choose(item: T) {
    onSelect(item);
    setText('');
    setResults([]);
  }

  return (
    <div className="search">
      <input
        type="search"
        placeholder={placeholder}
        value={text}
        onChange={(e) => setText(e.target.value)}
        aria-label={label}
      />
      {loading && <span className="muted"> searching…</span>}
      {error !== null && <ErrorMessage error={error} />}
      {query.length >= MIN_CHARS && !loading && error === null && results.length === 0 && (
        <p className="muted">Nothing found for “{query}”.</p>
      )}
      {results.length > 0 && (
        <ul className="search-results">
          {results.map((item) => (
            <li key={itemKey(item)}>
              <button type="button" onClick={() => choose(item)}>
                {itemLabel(item)}
                {itemHint && <span className="muted"> · {itemHint(item)}</span>}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
