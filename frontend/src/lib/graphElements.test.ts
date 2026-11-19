import { describe, expect, it } from 'vitest';
import type { NeighbourhoodResponse } from '../types';
import { edgeLabel, toElements } from './graphElements';

const DATA: NeighbourhoodResponse = {
  nodes: [
    { id: 's:a', label: 'alpha skill', type: 'Skill', isCenter: true },
    { id: 's:b', label: 'beta skill', type: 'Skill', isCenter: false },
    { id: 'o:1', label: 'occupation one', type: 'Occupation', isCenter: false },
  ],
  edges: [
    { source: 's:a', target: 's:b', type: 'RELATED_TO', relationType: 'essential' },
    { source: 'o:1', target: 's:a', type: 'REQUIRES_SKILL', relationType: 'optional' },
  ],
};

describe('toElements', () => {
  it('creates one Cytoscape node per API node, styled by type and centre', () => {
    const nodes = toElements(DATA).filter((e) => e.group === 'nodes');
    expect(nodes.map((n) => [n.data.id, n.classes])).toEqual([
      ['s:a', 'skill center'],
      ['s:b', 'skill'],
      ['o:1', 'occupation'],
    ]);
  });

  it('keeps the stored edge direction and labels the relationship', () => {
    const edges = toElements(DATA).filter((e) => e.group === 'edges');
    expect(edges.map((e) => [e.data.source, e.data.target, e.data.label, e.classes])).toEqual([
      ['s:a', 's:b', 'related (essential)', 'related'],
      ['o:1', 's:a', 'requires (optional)', 'requires'],
    ]);
  });

  it('gives every edge a unique id', () => {
    const ids = toElements(DATA)
      .filter((e) => e.group === 'edges')
      .map((e) => e.data.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it('handles an empty neighbourhood', () => {
    expect(toElements({ nodes: [], edges: [] })).toEqual([]);
  });
});

describe('edgeLabel', () => {
  it('omits the relation type when there is none', () => {
    expect(edgeLabel('RELATED_TO', null)).toBe('related');
  });
});
