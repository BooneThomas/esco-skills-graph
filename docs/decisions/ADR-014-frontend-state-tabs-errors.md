# ADR-014: Phase 9 Frontend — Tabs, State and Error Handling

## Status
Accepted (Phase 9)

## Context
Phase 9 adds the Skill Gap & Learning Path tab: choose an occupation, build a list of
"my skills", then call `POST /api/v1/skill-gap` and `POST /api/v1/learning-path`. The
plan leaves several choices open:
- how the tabs work;
- where the state lives;
- how the occupation search reuses the skill search;
- how errors are shown.

The student asked for few, finished screens, visible handling of 404/422/503, and no
backend changes.

## Options Considered and Decisions

**1. Tabs: router or plain state?**
- react-router: URLs per tab and the back button, but one more dependency.
- **Chosen: plain state** (`tab: 'graph' | 'gap'`). There are only two tabs, the app is a demo, and it keeps the promise of ADR-013 ("tabs with plain state, no router").

**2. What happens to a tab that is not visible?**
- Unmount both tabs: the form and the results of the gap tab would be lost on every switch.
- Keep both mounted and hide them: Cytoscape cannot lay out inside a hidden (0×0) element, so it would need resize handling.
- **Chosen: a mix.**
  - The **gap tab** stays mounted (`hidden`), so its inputs and results survive.
  - The **graph tab** is re-mounted when shown. Its only state (the history of centres) lives in `App`, so nothing is lost; the graph is fetched again.

**3. Searching occupations: copy `SkillSearch`, or a generic component?**
- **Chosen: one generic `SearchBox<T>`** with `search`, `itemKey`, `itemLabel` and `onSelect` props. It is used three times (graph skill search, occupation, my skills); `SkillSearch.tsx` was removed.
- The `search` function must be stable (module-level, `src/api/search.ts`), because it is an effect dependency; an inline arrow function would re-run the search on every render.

**4. Request state: separate booleans, or one value?**
- **Chosen: one value per call:** `{state: 'idle' | 'loading' | 'success' | 'error'}`, a TypeScript discriminated union. Impossible combinations (e.g. "loading and error at the same time") cannot be written.

**5. Stale results.** Any change to the occupation or to "my skills" clears both results, and a counter (`generation`, a `useRef`) makes sure that an answer to an outdated request is ignored. The screen never shows a result next to inputs it was not computed for.

**6. Error display.**
- **Chosen: one pure function, `describeError()`, and one `ErrorMessage` component**, used by every API call (the Phase 8 components were moved to it too).

| Status | Shown as | Retry button |
|---|---|---|
| 0 (network) | "API not reachable" | yes |
| 404 | "Not found" + backend detail | no |
| 422 | "Invalid input" + the invalid fields | no |
| 503 | "Database unavailable" | yes |
| 500 | "Server error" | yes |
| 502 / 504 | "API not reachable" (the proxy could not reach the API container) | yes |

- **Measured with the containers:**
  - Neo4j stopped: the API answered 503 with our JSON.
  - API container stopped: nginx answered 504 with an HTML page. That is why 504 is mapped too.
  - Update (Phase 11): since nginx re-resolves the API through Docker's DNS, a stopped API gives 502 ("api could not be resolved") after about 4 s; 502 was already mapped, so the UI text did not change.
- In normal use the UI cannot cause a 404 or 422, because every URI comes from a search result. These cases are covered by unit tests and can be shown via Swagger.

**7. Ordering of the learning path.** The frontend shows the backend's ranking unchanged (rank, proximity, closest current skill, reason). It never re-sorts, so the ranking logic stays in one place (ADR-008).

**8. Tests.** Again pure-function tests only (Vitest): error texts, add/remove skill, formatting. No component tests (ADR-013); the UI flow is tested manually by the student.

## Consequences
- **Positive:**
  - Small and explainable: one container component (`SkillGapTab`) holds the state; two presentational components render the results.
  - No backend changes.
- **Negative:**
  - Switching back to the Graph tab fetches the graph again.
  - No URL per tab.
  - "My skills" can only be added through search, not by pasting a list.
- **Risk:** the UI behaviour itself (clicks, layout) has no automated test.

## When I Would Choose Differently
- With more screens, deep links or shared state: react-router plus a data library such as TanStack Query, for caching, stale-request handling and retries.
- Component tests with Testing Library for the flows.
