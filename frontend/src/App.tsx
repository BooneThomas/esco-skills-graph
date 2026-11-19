import { useCallback, useState } from 'react';
import { GraphExplorer } from './components/GraphExplorer';
import { RelatedSkills } from './components/RelatedSkills';
import { SkillSearch } from './components/SkillSearch';
import type { SkillBase } from './types';

/**
 * Phase 8: one screen, the Graph Explorer.
 * State: the skill in the centre, plus a history so "Back" can undo a re-centre.
 * (Tabs for Skill Gap & Learning Path and Results are added in Phases 9 and 10.)
 */
export default function App() {
  const [history, setHistory] = useState<SkillBase[]>([]);
  const center = history.length > 0 ? history[history.length - 1] : null;

  // useCallback keeps the same function between renders, so components that
  // depend on it (the Cytoscape click handler) are not re-registered needlessly.
  const navigate = useCallback((skill: SkillBase) => {
    setHistory((h) => (h[h.length - 1]?.uri === skill.uri ? h : [...h, skill]));
  }, []);

  const back = () => setHistory((h) => h.slice(0, -1));

  return (
    <main>
      <header>
        <h1>ESCO Skills Graph — Graph Explorer</h1>
        <p className="muted">
          Data: ESCO v1.2.1 (13,939 skills, 3,039 occupations) in Neo4j, via the FastAPI backend.
        </p>
      </header>

      <SkillSearch onSelect={(skill) => setHistory([skill])} />

      {center ? (
        <>
          <div className="center-bar">
            <h2>{center.preferredLabel}</h2>
            <button type="button" onClick={back} disabled={history.length < 2}>
              ← Back
            </button>
          </div>
          <div className="layout">
            <GraphExplorer center={center} onNavigate={navigate} />
            <RelatedSkills center={center} onNavigate={navigate} />
          </div>
        </>
      ) : (
        <p className="muted">Search a skill to start, for example “python”.</p>
      )}

      <footer className="muted">
        This service uses the ESCO classification of the European Commission.
      </footer>
    </main>
  );
}
