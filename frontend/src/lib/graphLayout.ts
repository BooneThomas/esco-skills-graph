// Layout and hover helpers for the Cytoscape graph (tested headless in graphLayout.test.ts).
import type { Core, LayoutOptions, SingularElementArgument } from 'cytoscape';

/**
 * Force-directed layout ('cose') with more room than Cytoscape's defaults.
 * Chosen by measuring the real neighbourhood of "Python (computer programming)" for
 * 1/2 hops x 30/50/100 nodes (BUILD_LOG): node pairs closer than 40 px went from
 * 62–216 (defaults) to 14–18 with these values.
 */
export const LAYOUT_OPTIONS = {
  name: 'cose',
  randomize: false, // start from the positions of the 'circle' layout (deterministic)
  animate: false,
  padding: 30,
  nodeRepulsion: () => 50000, // default 2048: nodes push each other away much harder
  idealEdgeLength: () => 140, // default 32: longer "springs" between connected nodes
  nodeOverlap: 40, // default 4: stronger penalty when two nodes overlap
  gravity: 0.1, // default 1: weaker pull towards the centre, so the graph spreads out
  // In the browser the label boxes count as part of the node size, so labels also push
  // nodes apart. (Not measurable headless: there is no renderer to measure text.)
  nodeDimensionsIncludeLabels: true,
} as const satisfies LayoutOptions;

/** Same order as before: a fixed 'circle' start, then the force-directed layout. */
export function runLayout(cy: Core): void {
  cy.layout({ name: 'circle' }).run();
  cy.layout(LAYOUT_OPTIONS).run();
}

/**
 * After the container changed size (in/out of fullscreen): let Cytoscape re-measure
 * the container, then zoom/pan so the whole graph fills it, centred. Only the VIEW
 * changes; node positions stay as the layout computed them (no new layout run).
 */
export function fitToContainer(cy: Core): void {
  cy.resize();
  cy.fit(undefined, LAYOUT_OPTIONS.padding);
}

/**
 * Hover state as a CSS-like class (Cytoscape's stylesheet has no :hover).
 * Hovering a node also marks its edges, so their labels ("requires (optional)") show.
 */
export function setHover(element: SingularElementArgument, on: boolean): void {
  const targets = element.isNode() ? element.union(element.connectedEdges()) : element;
  if (on) targets.addClass('hover');
  else targets.removeClass('hover');
}
