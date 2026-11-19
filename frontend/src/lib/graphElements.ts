// Pure function: turn the API's neighbourhood (nodes + edges) into Cytoscape elements.
// Kept separate from the React component so it can be unit-tested without a browser.
import type { ElementDefinition } from 'cytoscape';
import type { NeighbourhoodResponse } from '../types';

/** Short edge label: "RELATED_TO (essential)" -> "related (essential)". */
export function edgeLabel(type: string, relationType: string | null): string {
  const name = type === 'RELATED_TO' ? 'related' : 'requires';
  return relationType ? `${name} (${relationType})` : name;
}

export function toElements(data: NeighbourhoodResponse): ElementDefinition[] {
  const nodes: ElementDefinition[] = data.nodes.map((node) => ({
    group: 'nodes',
    data: { id: node.id, label: node.label, type: node.type },
    // classes drive the styling: one colour per type, a highlight for the centre
    classes: [node.type.toLowerCase(), node.isCenter ? 'center' : ''].join(' ').trim(),
  }));
  const edges: ElementDefinition[] = data.edges.map((edge, index) => ({
    group: 'edges',
    data: {
      // index keeps the id unique even if two edges connect the same pair of nodes
      id: `e${index}:${edge.source}->${edge.target}`,
      source: edge.source,
      target: edge.target,
      label: edgeLabel(edge.type, edge.relationType),
    },
    classes: edge.type === 'RELATED_TO' ? 'related' : 'requires',
  }));
  return [...nodes, ...edges];
}
