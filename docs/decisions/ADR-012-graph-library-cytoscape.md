# ADR-012: Graph Visualisation — Cytoscape.js, Used Directly (No React Wrapper)

## Status
Accepted (Phase 8)

## Context
The Graph Explorer shows a bounded neighbourhood around one skill: at most 100 nodes
(API limit), skills and occupations, with directed RELATED_TO and REQUIRES_SKILL
edges. The user clicks a skill to re-centre. The plan (section 3) chose Cytoscape.js
via the `react-cytoscapejs` wrapper, and listed "use Cytoscape.js directly with React
refs" as the fallback for risk #6.

## Options Considered
1. **Cytoscape.js via `react-cytoscapejs`** (the plan).
   - Pros: elements as a React prop.
   - Cons: one more dependency, and the plan itself notes it "sometimes lags behind core Cytoscape updates". It is one more layer to explain.
2. **Cytoscape.js directly** (chosen).
   - React renders an empty `<div>` and keeps a `ref` to it. A `useEffect` creates the Cytoscape instance once and destroys it on unmount.
   - Pros: no wrapper, full control.
   - Cons: about 20 extra lines (create, destroy, register click handler).
3. **react-force-graph**.
   - Pros: physics and 3D.
   - Cons: for fewer than 100 nodes we want a readable static picture, not a simulation (plan section 3).
4. **D3.js**.
   - Cons: low level; the layout, zoom and click handling would all be our own code.
5. **vis-network**.
   - Pros: similar features.
   - Cons: smaller community, and the plan had already chosen Cytoscape.

## Decision
Cytoscape.js 3.35.0, used directly. It ships its own TypeScript types, so no
`@types/cytoscape` is needed.
- **Data:** a pure function `toElements()` (`src/lib/graphElements.ts`) turns the API's `{nodes, edges}` into Cytoscape elements. It is unit-tested.
- **Styling:**
  - skills are blue circles, occupations orange rounded rectangles;
  - the centre is larger, with a black border;
  - RELATED_TO edges are blue lines, REQUIRES_SKILL edges dashed;
  - arrows show the direction stored in Neo4j (ADR-005);
  - edge labels: "related (essential)", "requires (optional)".
- **Layout:** `circle` first (a fixed starting position per node, by order), then `cose` (force-directed) with `randomize: false`. The plan asked for "force-directed but deterministic"; `cose` alone starts from random positions. Starting from `circle` aims at the same picture for the same data. Update (Phase 11 readability fix): verified by a headless test (`graphLayout.test.ts`: two runs give identical positions); the `cose` settings were made roomier and labels of occupations and edges now show on hover only (BUILD_LOG).
- **Interaction:** clicking a skill re-centres on it (a new API call). Clicking an occupation only shows its details: the API has no neighbourhood endpoint for occupations, and adding one would change the backend.
- **Details panel:** label, type and URI. The node description from the plan is not shown, because the neighbourhood response has no description field. Adding one would be a backend change.

## Consequences
- **Positive:**
  - One graph dependency instead of two.
  - The React and Cytoscape responsibilities are clearly split: React owns the state and the data, Cytoscape owns the canvas.
- **Negative:**
  - Cytoscape is large: the production JavaScript bundle is 606 kB (minified, before gzip, measured with `ls` on `dist/assets`; the build warns about chunks over 500 kB).
  - Canvas rendering is not inspectable with the browser's DOM tools, and the graph itself has no component test.
- **Risk:** `useEffect` cleanup mistakes (double instances). Mitigated by creating the instance once, destroying it on unmount, and React StrictMode (which runs effects twice in development to expose such bugs).

## When I Would Choose Differently
- For thousands of nodes I would use a WebGL renderer (e.g. Sigma.js), because canvas rendering slows down at that scale.
- For a React-heavy team that wants declarative props, the wrapper is fine once it supports the React version in use.
