import cytoscape, { type Core, type EventObject, type StylesheetJson } from 'cytoscape';
import { useEffect, useRef, useState } from 'react';
import { getNeighbourhood } from '../api/client';
import { toElements } from '../lib/graphElements';
import type { GraphNode, NeighbourhoodResponse, SkillBase } from '../types';
import { ErrorMessage } from './ErrorMessage';

interface Props {
  center: SkillBase;
  onNavigate: (skill: SkillBase) => void; // re-centre on another skill
}

// CSS-like styling: selectors (classes from toElements) -> visual properties.
const STYLE: StylesheetJson = [
  {
    selector: 'node',
    style: {
      label: 'data(label)',
      'font-size': 9,
      'text-wrap': 'wrap',
      'text-max-width': '90px',
      width: 18,
      height: 18,
    },
  },
  { selector: 'node.skill', style: { 'background-color': '#2f6fb3' } },
  {
    selector: 'node.occupation',
    style: { 'background-color': '#d08a1c', shape: 'round-rectangle' },
  },
  {
    selector: 'node.center',
    style: {
      width: 30,
      height: 30,
      'border-width': 3,
      'border-color': '#111',
      'font-weight': 'bold',
    },
  },
  {
    selector: 'edge',
    style: {
      width: 1.5,
      'curve-style': 'bezier',
      'target-arrow-shape': 'triangle', // arrows show the direction stored in Neo4j
      label: 'data(label)',
      'font-size': 7,
      color: '#555',
      'text-rotation': 'autorotate',
    },
  },
  { selector: 'edge.related', style: { 'line-color': '#2f6fb3', 'target-arrow-color': '#2f6fb3' } },
  {
    selector: 'edge.requires',
    style: { 'line-color': '#d9b26b', 'target-arrow-color': '#d9b26b', 'line-style': 'dashed' },
  },
];

/**
 * Graph view of GET /api/v1/skills/{uri}/neighbourhood, rendered with Cytoscape.js.
 * Click a skill node to re-centre on it; click any node to see its details.
 */
export function GraphExplorer({ center, onNavigate }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const cyRef = useRef<Core | null>(null);
  const [depth, setDepth] = useState(1);
  const [limit, setLimit] = useState(50);
  const [data, setData] = useState<NeighbourhoodResponse | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [reload, setReload] = useState(0); // "Try again" increments this to re-run the fetch
  const [loading, setLoading] = useState(false);
  const [selected, setSelected] = useState<GraphNode | null>(null);

  // 1. Create the Cytoscape instance once, destroy it when the component unmounts.
  useEffect(() => {
    const cy = cytoscape({
      container: containerRef.current,
      style: STYLE,
      minZoom: 0.3,
      maxZoom: 3,
    });
    cyRef.current = cy;
    return () => cy.destroy();
  }, []);

  // 2. Fetch the neighbourhood whenever the centre, depth or limit changes.
  useEffect(() => {
    let cancelled = false; // ignore a slow response for a previous centre
    setLoading(true);
    setSelected(null);
    getNeighbourhood(center.uri, depth, limit)
      .then((result) => {
        if (!cancelled) {
          setData(result);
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
  }, [center.uri, depth, limit, reload]);

  // 3. Draw the data: replace all elements, then lay them out.
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy || !data) return;
    cy.elements().remove();
    cy.add(toElements(data));
    // 'circle' gives every node a fixed start position (by order), so the force-directed
    // 'cose' layout starts from the same place each time instead of from random positions.
    cy.layout({ name: 'circle' }).run();
    cy.layout({ name: 'cose', randomize: false, animate: false, padding: 20 }).run();
  }, [data]);

  // 4. Clicks: show details; a skill that is not the centre becomes the new centre.
  useEffect(() => {
    const cy = cyRef.current;
    if (!cy || !data) return;
    const onTap = (event: EventObject) => {
      const node = data.nodes.find((n) => n.id === event.target.id());
      if (!node) return;
      setSelected(node);
      if (node.type === 'Skill' && !node.isCenter) {
        onNavigate({ uri: node.id, preferredLabel: node.label });
      }
    };
    cy.on('tap', 'node', onTap);
    return () => {
      cy.off('tap', 'node', onTap);
    };
  }, [data, onNavigate]);

  const skills = data?.nodes.filter((n) => n.type === 'Skill').length ?? 0;
  const occupations = data?.nodes.filter((n) => n.type === 'Occupation').length ?? 0;

  return (
    <section className="panel">
      <div className="panel-header">
        <h2>Graph</h2>
        <label>
          ESCO hops{' '}
          <select value={depth} onChange={(e) => setDepth(Number(e.target.value))}>
            <option value={1}>1</option>
            <option value={2}>2</option>
          </select>
        </label>
        <label>
          max nodes{' '}
          <select value={limit} onChange={(e) => setLimit(Number(e.target.value))}>
            <option value={30}>30</option>
            <option value={50}>50</option>
            <option value={100}>100</option>
          </select>
        </label>
        {loading && <span className="muted">loading…</span>}
      </div>
      {error !== null && <ErrorMessage error={error} onRetry={() => setReload((n) => n + 1)} />}
      {data && (
        <p className="muted">
          {skills} skills (blue) · {occupations} occupations (orange) · {data.edges.length} edges.
          Click a blue skill to re-centre.
        </p>
      )}
      <div ref={containerRef} className="graph" aria-label="Skill graph" />
      {selected && (
        <div className="details">
          <strong>{selected.label}</strong> <span className="muted">({selected.type})</span>
          <br />
          <a href={selected.id} target="_blank" rel="noreferrer">
            {selected.id}
          </a>
          {selected.type === 'Occupation' && (
            <p className="muted">
              Occupations cannot be re-centred: the API has a neighbourhood endpoint for skills
              only.
            </p>
          )}
        </div>
      )}
    </section>
  );
}
