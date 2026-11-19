import { useRef, useState } from 'react';
import { getLearningPath, getSkillGap } from '../api/client';
import { findOccupations, findSkills } from '../api/search';
import { addSkill, removeSkill } from '../lib/profile';
import type {
  LearningPathResponse,
  OccupationSummary,
  SkillBase,
  SkillGapRequest,
  SkillGapResponse,
} from '../types';
import { ErrorMessage } from './ErrorMessage';
import { LearningPathResult } from './LearningPathResult';
import { SearchBox } from './SearchBox';
import { SkillGapResult } from './SkillGapResult';

/** loading -> success | error; `idle` = nothing requested yet (or inputs changed). */
type Call<T> =
  | { state: 'idle' }
  | { state: 'loading' }
  | { state: 'success'; data: T }
  | { state: 'error'; error: unknown };

const IDLE = { state: 'idle' } as const;

/**
 * Phase 9 tab: choose a target occupation, build "my skills", then ask the backend for
 * the skill gap (POST /skill-gap) and the learning path (POST /learning-path).
 */
export function SkillGapTab() {
  const [occupation, setOccupation] = useState<OccupationSummary | null>(null);
  const [mySkills, setMySkills] = useState<SkillBase[]>([]);
  const [gap, setGap] = useState<Call<SkillGapResponse>>(IDLE);
  const [path, setPath] = useState<Call<LearningPathResponse>>(IDLE);

  // Results belong to the inputs they were computed for: any input change clears them,
  // so the screen never shows an old result next to new inputs. `generation` also covers
  // a request that is still running when the inputs change: its answer is ignored.
  const generation = useRef(0);

  function clearResults() {
    generation.current += 1;
    setGap(IDLE);
    setPath(IDLE);
  }

  function chooseOccupation(o: OccupationSummary) {
    setOccupation(o);
    clearResults();
  }

  function changeSkills(next: SkillBase[]) {
    setMySkills(next);
    clearResults();
  }

  function request(): SkillGapRequest | null {
    return occupation
      ? { occupationUri: occupation.uri, currentSkillUris: mySkills.map((s) => s.uri) }
      : null;
  }

  async function analyse() {
    const body = request();
    if (!body) return;
    const run = generation.current;
    setGap({ state: 'loading' });
    try {
      const data = await getSkillGap(body);
      if (run === generation.current) setGap({ state: 'success', data });
    } catch (error) {
      if (run === generation.current) setGap({ state: 'error', error });
    }
  }

  async function generatePath() {
    const body = request();
    if (!body) return;
    const run = generation.current;
    setPath({ state: 'loading' });
    try {
      const data = await getLearningPath(body);
      if (run === generation.current) setPath({ state: 'success', data });
    } catch (error) {
      if (run === generation.current) setPath({ state: 'error', error });
    }
  }

  return (
    <div>
      <section className="panel form">
        <h2>1. Target occupation</h2>
        <SearchBox
          label="Search an occupation"
          placeholder="Search an occupation, e.g. software developer"
          search={findOccupations}
          itemKey={(o) => o.uri}
          itemLabel={(o) => o.preferredLabel}
          itemHint={(o) => `ISCO ${o.iscoGroup ?? '?'}`}
          onSelect={chooseOccupation}
        />
        {occupation ? (
          <p>
            Selected: <strong>{occupation.preferredLabel}</strong>{' '}
            <span className="muted">(ISCO {occupation.iscoGroup ?? '?'})</span>
          </p>
        ) : (
          <p className="muted">No occupation selected yet.</p>
        )}

        <h2>2. My skills</h2>
        <SearchBox
          label="Add a skill"
          placeholder="Add a skill you have, e.g. python"
          search={findSkills}
          itemKey={(s) => s.uri}
          itemLabel={(s) => s.preferredLabel}
          itemHint={(s) => s.skillType ?? 'unknown type'}
          onSelect={(s) => changeSkills(addSkill(mySkills, s))}
        />
        {mySkills.length === 0 ? (
          <p className="muted">No skills added: everything will count as missing.</p>
        ) : (
          <ul className="chips">
            {mySkills.map((s) => (
              <li key={s.uri}>
                {s.preferredLabel}{' '}
                <button
                  type="button"
                  aria-label={`Remove ${s.preferredLabel}`}
                  onClick={() => changeSkills(removeSkill(mySkills, s.uri))}
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
        )}

        <h2>3. Results</h2>
        <div className="actions">
          <button type="button" onClick={analyse} disabled={!occupation || gap.state === 'loading'}>
            Analyse skill gap
          </button>
          <button
            type="button"
            onClick={generatePath}
            disabled={!occupation || path.state === 'loading'}
          >
            Generate learning path
          </button>
          {!occupation && <span className="muted">Choose an occupation first.</span>}
        </div>
      </section>

      <div className="layout-even">
        <div>
          {gap.state === 'loading' && <p className="muted">Computing the skill gap…</p>}
          {gap.state === 'error' && <ErrorMessage error={gap.error} onRetry={analyse} />}
          {gap.state === 'success' && <SkillGapResult gap={gap.data} />}
        </div>
        <div>
          {path.state === 'loading' && <p className="muted">Computing the learning path…</p>}
          {path.state === 'error' && <ErrorMessage error={path.error} onRetry={generatePath} />}
          {path.state === 'success' && <LearningPathResult path={path.data} />}
        </div>
      </div>
    </div>
  );
}
