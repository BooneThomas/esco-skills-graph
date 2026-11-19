// One place that turns any error into text for the user (ADR-014).
// The backend always answers {"detail", "status_code"} (Phase 7); ApiError carries that.
import { ApiError } from '../api/client';

export interface ErrorText {
  title: string;
  detail: string;
  retry: boolean; // true when trying again can help (server/database/network problems)
}

export function describeError(error: unknown): ErrorText {
  if (!(error instanceof ApiError)) {
    return { title: 'Unexpected error', detail: String(error), retry: true };
  }
  switch (error.status) {
    case 0:
      return {
        title: 'API not reachable',
        detail: 'The backend did not answer. Is `docker compose up` running?',
        retry: true,
      };
    case 404:
      return { title: 'Not found', detail: error.message, retry: false };
    case 422:
      return {
        title: 'Invalid input',
        detail:
          error.fields.length > 0
            ? `Check: ${error.fields.join(', ')}. ${error.message}`
            : error.message,
        retry: false,
      };
    case 503:
      return {
        title: 'Database unavailable',
        detail: 'Neo4j is not reachable right now (starting or stopped). Try again in a moment.',
        retry: true,
      };
    case 500:
      return { title: 'Server error', detail: error.message, retry: true };
    case 502:
    case 504:
      // nginx (Docker) or the Vite proxy (dev) could not reach the FastAPI container
      return {
        title: 'API not reachable',
        detail: `The web server could not reach the backend (HTTP ${error.status}). Is the api container running?`,
        retry: true,
      };
    default:
      return { title: `Error ${error.status}`, detail: error.message, retry: error.status >= 500 };
  }
}
