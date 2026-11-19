import { useCallback, useState } from 'react';
import { findSkills } from './api/search';
import { BenchmarkResults } from './components/BenchmarkResults';
import { GraphExplorer } from './components/GraphExplorer';
import { RelatedSkills } from './components/RelatedSkills';
import { SearchBox } from './components/SearchBox';
import { SkillGapTab } from './components/SkillGapTab';
import type { SkillBase } from './types';

type Tab = 'graph' | 'gap' | 'results';

/**
 * Two tabs with plain React state, no router (ADR-013/014).
 * - Graph tab: re-mounted when shown (Cytoscape cannot lay out inside a hidden 0x0
 *   element). Its state (the history) lives HERE, so nothing is lost.
 * - Skill gap tab: always mounted, only hidden, so its form and results survive.
 * - Results tab: static data from the build (ADR-015), simply rendered when shown.
 */
export default function App() {
  const [tab, setTab] = useState<Tab>('graph');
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
        <h1>ESCO Skills Graph</h1>
        <p className="muted">
          Data: ESCO v1.2.1 (13,939 skills, 3,039 occupations) in Neo4j, via the FastAPI backend.
        </p>
        <nav className="tabs" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'graph'}
            onClick={() => setTab('graph')}
          >
            Graph Explorer
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'gap'}
            onClick={() => setTab('gap')}
          >
            Skill Gap &amp; Learning Path
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === 'results'}
            onClick={() => setTab('results')}
          >
            Benchmark Results
          </button>
        </nav>
      </header>

      {tab === 'graph' && (
        <div role="tabpanel">
          <SearchBox
            label="Search a skill"
            placeholder="Search a skill, e.g. python"
            search={findSkills}
            itemKey={(s) => s.uri}
            itemLabel={(s) => s.preferredLabel}
            itemHint={(s) => s.skillType ?? 'unknown type'}
            onSelect={(s) => setHistory([{ uri: s.uri, preferredLabel: s.preferredLabel }])}
          />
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
        </div>
      )}

      <div role="tabpanel" hidden={tab !== 'gap'}>
        <SkillGapTab />
      </div>

      {tab === 'results' && (
        <div role="tabpanel">
          <BenchmarkResults />
        </div>
      )}

      <footer className="muted">
        This service uses the ESCO classification of the European Commission.
      </footer>
    </main>
  );
}
