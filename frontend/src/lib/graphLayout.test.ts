// Headless Cytoscape (no browser): checks the layout spacing, its determinism, and hover.
import cytoscape, { type Core } from 'cytoscape';
import { describe, expect, it } from 'vitest';
import type { NeighbourhoodResponse } from '../types';
import { toElements } from './graphElements';
import { LAYOUT_OPTIONS, runLayout, setHover } from './graphLayout';

/** A 30-node neighbourhood like the real one: centre, 9 related skills, 20 occupations. */
function neighbourhood(): NeighbourhoodResponse {
  const skills = Array.from({ length: 9 }, (_, i) => `s${i}`);
  const occupations = Array.from({ length: 20 }, (_, i) => `o${i}`);
  return {
    nodes: [
      { id: 'c', label: 'centre', type: 'Skill', isCenter: true },
      ...skills.map((id) => ({ id, label: id, type: 'Skill' as const, isCenter: false })),
      ...occupations.map((id) => ({ id, label: id, type: 'Occupation' as const, isCenter: false })),
    ],
    edges: [
      ...skills.map((s) => ({
        source: 'c',
        target: s,
        type: 'RELATED_TO' as const,
        relationType: null,
      })),
      ...occupations.map((o) => ({
        source: o,
        target: 'c',
        type: 'REQUIRES_SKILL' as const,
        relationType: 'essential' as const,
      })),
    ],
  };
}

function laidOut(layout: (cy: Core) => void): Core {
  const cy = cytoscape({
    headless: true,
    elements: toElements(neighbourhood()),
    style: [{ selector: 'node', style: { width: 18, height: 18 } }],
  });
  layout(cy);
  return cy;
}

function closePairs(cy: Core, distance: number): number {
  const pos = cy.nodes().map((n) => n.position());
  let count = 0;
  for (let i = 0; i < pos.length; i++)
    for (let j = i + 1; j < pos.length; j++)
      if (Math.hypot(pos[i].x - pos[j].x, pos[i].y - pos[j].y) < distance) count++;
  return count;
}

describe('layout', () => {
  it('spreads the nodes out much more than the cose defaults', () => {
    const defaults = laidOut((cy) => {
      cy.layout({ name: 'circle' }).run();
      cy.layout({ name: 'cose', randomize: false, animate: false }).run();
    });
    const ours = laidOut(runLayout);
    expect(closePairs(ours, 40)).toBeLessThan(closePairs(defaults, 40) / 2);
    expect(ours.elements().boundingBox().w).toBeGreaterThan(defaults.elements().boundingBox().w);
  });

  it('gives the same positions for the same data (deterministic start)', () => {
    const first = laidOut(runLayout)
      .nodes()
      .map((n) => n.position());
    const second = laidOut(runLayout)
      .nodes()
      .map((n) => n.position());
    expect(second).toEqual(first);
  });

  it('keeps the plan settings: no randomize, no animation', () => {
    expect(LAYOUT_OPTIONS).toMatchObject({ name: 'cose', randomize: false, animate: false });
  });
});

describe('setHover', () => {
  it('marks a node AND its edges, and removes the mark again', () => {
    const cy = laidOut(runLayout);
    const occupation = cy.getElementById('o0');
    setHover(occupation, true);
    expect(occupation.hasClass('hover')).toBe(true);
    expect(occupation.connectedEdges().filter('.hover').length).toBe(
      occupation.connectedEdges().length,
    );
    expect(cy.getElementById('s0').hasClass('hover')).toBe(false); // other nodes untouched
    setHover(occupation, false);
    expect(cy.elements('.hover').length).toBe(0);
  });

  it('marks only the edge itself when an edge is hovered', () => {
    const cy = laidOut(runLayout);
    const edge = cy.edges()[0];
    setHover(edge, true);
    expect(cy.elements('.hover').map((e) => e.id())).toEqual([edge.id()]);
  });
});
