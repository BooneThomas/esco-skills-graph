import { describeError } from '../lib/errors';

interface Props {
  error: unknown;
  onRetry?: () => void; // shown only when trying again can help (503, 500, network)
}

/** Visible, consistent error box for every API call (404 / 422 / 503 / 500 / network). */
export function ErrorMessage({ error, onRetry }: Props) {
  const { title, detail, retry } = describeError(error);
  return (
    <div className="error-box" role="alert">
      <strong>{title}</strong>
      <p>{detail}</p>
      {retry && onRetry && (
        <button type="button" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}
