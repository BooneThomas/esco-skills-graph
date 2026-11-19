import { formatProximity } from '../lib/format';
import type { LearningPathResponse } from '../types';

/**
 * Result of POST /api/v1/learning-path: the missing skills in the backend's order
 * (essential first; then ESCO <= 2 hops, co-occurrence, none — ADR-008).
 * The frontend does NOT re-sort: the ranking is the backend's responsibility.
 */
export function LearningPathResult({ path }: { path: LearningPathResponse }) {
  return (
    <section className="panel">
      <h2>Learning path — {path.occupation.preferredLabel}</h2>
      <p className="muted">
        {path.count} missing skill{path.count === 1 ? '' : 's'}, closest to what you know first.
        Order: essential before optional; then ESCO relation (≤ 2 hops), co-occurrence, no
        connection.
      </p>
      {path.count === 0 ? (
        <p>Nothing to learn: you already have every required skill.</p>
      ) : (
        <ol className="path">
          {path.learningPath.map((item) => (
            <li key={item.skill.uri} className={`path-item tier-${item.proximity.source}`}>
              <div>
                <span className="rank">#{item.rank}</span>{' '}
                <strong>{item.skill.preferredLabel}</strong>{' '}
                <span className={`badge badge-${item.relationType}`}>{item.relationType}</span>
              </div>
              <div className="muted">
                Proximity: {formatProximity(item.proximity)}
                {item.closestCurrentSkill && (
                  <> · closest skill you have: {item.closestCurrentSkill.preferredLabel}</>
                )}
              </div>
              <div className="reason">{item.reason}</div>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
