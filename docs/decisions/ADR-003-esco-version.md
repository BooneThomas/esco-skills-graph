# ADR-003: ESCO v1.2.1, English, CSV

## Status
Accepted

## Context
The project needs one fixed snapshot of the ESCO classification. The download page
(https://esco.ec.europa.eu/en/use-esco/download) offers versions v1.0.3 up to v1.2.1,
six file formats (RDF, TTL, ODS, CSV, XML, JSON-LD) and 28 languages. All later numbers
(import counts, benchmark results, API examples) depend on this choice, so it must be
fixed and documented before the import is written.

## Options Considered
1. **v1.2.1, English, CSV** — the current version on the site ("Last update 10/12/2025").
   Pros: most recent data, plain tabular files that Python's `csv` module reads without
   extra libraries, one file per concept type or relation, URIs as join keys.
   Cons: one language only; some semantics (e.g. the exact RDF property behind a
   column) are only visible through the bundled `dictionary_en.csv`.
2. **An older version (e.g. v1.1.x)** — Pros: more blog posts and tutorials use it.
   Cons: outdated content, no technical benefit; column names may differ anyway.
3. **RDF / TTL (all languages)** — Pros: the native linked-data form, all languages,
   exact properties. Cons: requires an RDF parser (new dependency), much larger, and
   a graph-to-graph mapping that is harder to explain than reading CSV rows.

## Decision
We use **ESCO v1.2.1, English, CSV** (the "classification" package, 19 CSV files).
It is the current release, and CSV keeps the ETL simple: standard library only, every
file can be inspected in a text editor or spreadsheet, and the import logic is easy to
explain. English is enough for the API and the demo.

How we know which version we have: the CSV files themselves do not contain a version
number (checked: no version string in `conceptSchemes_en.csv`). The version is the one
selected in the download form. **Confirmed by the student (Thomas) on 2026-11-19:**
the files in `data/` were downloaded as ESCO v1.2.1, English, CSV, and are the files
that were inspected in Phase 1. The file timestamps in the zip (2025-12-16) are
consistent with the v1.2.1 release date. The version is recorded in
`scripts/download_esco.py` (`ESCO_VERSION`) and in the inspection report.

## Consequences
- **Positive:** reproducible snapshot; no extra libraries; real column names are now
  verified (see BUILD_LOG Phase 1) and pinned in `REQUIRED_FILES`.
- **Negative:** labels exist in English only; multilingual search is out of scope.
- **Risks:** a future ESCO release may rename columns. `scripts/download_esco.py`
  checks the required columns and fails with a clear message if they change.
- **Licence:** ESCO is reusable under Commission Decision 2011/833/EU with attribution
  ("This service uses the ESCO classification of the European Commission."). The data
  is not modified in the CSV files; any filtering or deduplication done during import
  is documented in BUILD_LOG.

## When I Would Choose Differently
If the application had to support several languages, or had to stay linked to the
live ESCO linked-data graph, I would import the RDF/TTL "all languages" package with an
RDF library (e.g. rdflib, or Neo4j's neosemantics plugin) instead of CSV.
