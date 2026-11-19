import { formatPercentage } from '../lib/format';
import type { SkillBase, SkillGapResponse } from '../types';

function CoverageBar({
  label,
  covered,
  total,
  percentage,
}: {
  label: string;
  covered: number;
  total: number;
  percentage: number | null;
}) {
  return (
    <div className="coverage">
      <span>
        {label}: {covered} / {total} ({formatPercentage(percentage)})
      </span>
      <div className="bar" aria-hidden="true">
        <div className="bar-fill" style={{ width: `${percentage ?? 0}%` }} />
      </div>
    </div>
  );
}

function SkillList({
  title,
  skills,
  kind,
}: {
  title: string;
  skills: SkillBase[];
  kind: 'covered' | 'missing';
}) {
  return (
    <details open={kind === 'missing'}>
      <summary>
        {title} ({skills.length})
      </summary>
      {skills.length === 0 ? (
        <p className="muted">none</p>
      ) : (
        <ul className={`skill-list ${kind}`}>
          {skills.map((s) => (
            <li key={s.uri}>{s.preferredLabel}</li>
          ))}
        </ul>
      )}
    </details>
  );
}

/** Result of POST /api/v1/skill-gap: coverage bars + covered/missing lists. */
export function SkillGapResult({ gap }: { gap: SkillGapResponse }) {
  const c = gap.coverage;
  return (
    <section className="panel">
      <h2>Skill gap — {gap.occupation.preferredLabel}</h2>
      <CoverageBar
        label="Essential"
        covered={c.essentialCovered}
        total={c.essentialTotal}
        percentage={c.essentialPercentage}
      />
      <CoverageBar
        label="Optional"
        covered={c.optionalCovered}
        total={c.optionalTotal}
        percentage={c.optionalPercentage}
      />
      <SkillList title="Missing essential" skills={gap.missingSkills.essential} kind="missing" />
      <SkillList title="Missing optional" skills={gap.missingSkills.optional} kind="missing" />
      <SkillList title="Covered essential" skills={gap.coveredSkills.essential} kind="covered" />
      <SkillList title="Covered optional" skills={gap.coveredSkills.optional} kind="covered" />
    </section>
  );
}
