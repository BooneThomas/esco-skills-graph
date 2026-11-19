# CLAUDE.md

## Project
ESCO Skills Graph: the European ESCO taxonomy (occupations, skills, and their relations)
imported into Neo4j and exposed through a FastAPI backend with three core endpoints
(related skills, skill gap, learning path). A benchmark compares Neo4j multi-hop
traversals against PostgreSQL recursive CTEs. A React + Cytoscape.js frontend comes later.
Everything runs with Docker Compose. Owner: Thomas (student), who must be able to
explain and defend every decision in his interview with TechWolf on Friday
27 November 2026.

## Session start
1. Read `docs/PROGRESS.md` to find the current phase.
2. Read ONLY the section of `PROJECT_PLAN.md` for that phase (section 9) plus the
   sections it references (e.g. section 4 graph model, section 5 API, section 6
   algorithms, section 7 benchmark). Do NOT re-read the whole plan.
3. Work on one phase at a time, and only start a phase when Thomas says so.
   Status: phases 0–10 done; see PROGRESS.md for Phase 11/12 and the optional Phase X.

## Working rules (summary of PROJECT_PLAN.md section 11)
- NEVER run git write commands (add, commit, push, merge, rebase, reset, tag, config).
  Read-only git (status, diff, log) is fine.
- No mention of AI, Claude, "Generated with" or "Co-authored-by" anywhere: files,
  code comments, docs, or proposed commit messages.
- At the end of a phase: tests + ruff pass, docs updated, `.gitignore` checked
  (no CSVs, no `.env`, no secrets), then give the exact git commands with explicit
  `git add` paths (never `git add .`), an imperative commit message, and
  `git push origin main`. Then STOP until Thomas confirms the commit.
- Never invent numbers (counts, timings, benchmark results). Only real run output.
- Write an ADR (`docs/decisions/ADR-NNN-*.md`) at the moment a non-trivial decision is made.
- After each task: update `docs/BUILD_LOG.md` and `docs/PROGRESS.md`.
- Every phase ends with a "Student check" (5 questions + answers) in BUILD_LOG.md.
- No libraries/features outside the plan without asking first. If an architectural
  decision is not settled by the plan: stop and ask.
- Keep code simple, typed, commented where the reasoning is not obvious.
- Be token-efficient: no re-reading large files, no long repeated summaries.

## Language
- Chat with Thomas in Dutch.
- All files, code, comments, docs and commit messages in English.
  Exception (student's request): `docs/STUDY_GUIDE.md` is written in Dutch.
