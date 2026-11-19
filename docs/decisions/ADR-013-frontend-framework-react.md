# ADR-013: Frontend — React 18 + Vite 6 + TypeScript, Small and Pinned

## Status
Accepted (Phase 8)

## Context
The frontend must show the API's results (Graph Explorer now; Skill Gap & Learning Path
in Phase 9; benchmark Results in Phase 10). It must stay small enough for the student
to explain every file in an interview. The plan (section 3) chose React 18 + Vite +
TypeScript with ESLint + Prettier. Since the plan was written, newer major versions
exist, and the local development machine runs Node 20.17.0.

## Options Considered
1. **React 18 + Vite + TypeScript** (the plan).
   - Pros: the most widely used combination; types document the API contract.
2. **Vue or Svelte.**
   - Pros: viable alternatives.
   - Cons: the plan chose React for its ecosystem.
3. **Plain HTML/JS.**
   - Cons: manual DOM updates, no types.

Version and tooling choices made in Phase 8:
- **React 18.3.1 or 19?** 18.3.1, as the plan says. Nothing here needs React 19.
- **Vite 6.4.6 or 7/8?** Vite 6. Newer Vite majors require Node 20.19 or higher, and the development machine has 20.17.0. Vite 6 supports Node 18/20/22.
- **Scaffold with `npm create vite@latest`?** No. It installs the latest versions with `^` ranges and extra files. The configuration was written by hand instead, with **exact** versions (agent rule 7) and one `tsconfig.json`.
- **`.eslintrc.cjs` (plan) or `eslint.config.js`?** `eslint.config.js`. ESLint 9 uses the "flat config" format by default; the old format is deprecated.
- **Tabs with react-router or plain state?** Neither yet. Phase 8 has one screen, and empty tabs would be "half-finished screens", which the student asked to avoid. Tabs (plain state, no router) arrive in Phase 9.
- **Tests: Vitest + Testing Library + jsdom?** Vitest only, in the Node environment. The tested code is the API client (with a fake `fetch`) and the pure graph mapping. No component tests, so no extra DOM libraries.
- **Vitest 3.2.7 or 4.1.12?** 4.1.12. `npm audit` reported 1 moderate and 2 critical advisories in Vitest 3's dependencies (`@vitest/mocker`, `tinypool`). 4.1.12 fixes them, supports Vite 6 and Node 20, and `npm audit` now reports 0 vulnerabilities.
- **A UI component library?** No: 154 lines of plain CSS.
- **Docker:** a multi-stage build, `node:20.17.0-alpine` (build) → `nginx:1.27.5-alpine` (serve), pinned like Neo4j. nginx also forwards `/api` to the backend.

## Decision
React 18.3.1, Vite 6.4.6, TypeScript 5.9.3 (strict), ESLint 9 flat config +
typescript-eslint + react-hooks rules, Prettier, Vitest 4.1.12. All versions are
exact in `package.json` and locked in `package-lock.json`.

The browser only calls relative `/api/...` URLs:
- in development, the Vite proxy forwards them to `localhost:8000`;
- in Docker, nginx forwards them to `api:8000`.

Both are the same origin for the browser, so the code needs no CORS handling or
backend URL setting.

## Consequences
- **Positive:**
  - Small and explainable: App plus 3 components, 1 hook, 1 client, 1 pure helper (867 lines of source incl. types and CSS).
  - The types catch API contract mistakes at build time.
  - CI checks lint, formatting, types, tests and the build.
  - The image is 74.4 MB.
- **Negative:**
  - Not on the newest majors (React 19, Vite 7+).
  - No component tests: the UI behaviour is checked manually.
- **Risk:** the Node versions drift apart. Mitigation: CI, the Docker build and development all use Node 20.17.0.

## When I Would Choose Differently
- With a team, more screens or shared state, I would add react-router and a data-fetching library (e.g. TanStack Query, for caching, retries and race handling), plus component tests with Testing Library.
- On Node 20.19+ or 22, I would move to the current Vite major.
