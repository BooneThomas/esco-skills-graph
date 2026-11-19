# ADR-006: Import Strategy — Python Driver Batches with MERGE, Fail Loudly

## Status
Accepted

## Context
About 17,000 nodes and 156,000 relationships have to be loaded from 8 CSV files into
Neo4j. Running the import a second time must not create duplicates. Phase 1 found
small data issues that need cleaning:
- 25 duplicate URIs (the copies differ only in `modifiedDate`);
- empty strings in some columns (e.g. 5 skills without `skillType`).

## Options Considered
1. **`LOAD CSV` in Cypher.**
   - Pros: the fastest option, and no Python code is needed.
   - Cons:
     - The files must be inside the container's `import/` folder, so we would need an
       extra Docker volume.
     - Cleaning (deduplication, empty string to null) has to be written in Cypher.
     - The CSV parsing differs from the parser the Phase 1 inspection used.
2. **`neo4j-admin database import`.**
   - Pros: very fast for huge datasets.
   - Cons:
     - It only works on an empty database, so it is not idempotent.
     - It needs a separate header format and has to run while the database is offline.
3. **Python driver, `UNWIND $rows` in batches of 1,000, `MERGE` on `uri`** (chosen).
   - Pros:
     - Reuses the CSV reader from Phase 1.
     - Cleaning happens in plain Python.
     - Runs from the host against the running container.
   - Cons: slower than `LOAD CSV`, but irrelevant at this size (measured: 22.7 s for
     the first run, 11.6 s for a re-run).

Also decided:
- **MERGE vs CREATE.** `CREATE` always adds a new node, so a second run would double
  the graph. `MERGE` matches on the uri first and creates only if nothing is found.
  Combined with the uniqueness constraints, the lookup uses an index and duplicates are
  impossible.
- **Relationships are MERGEd without their property**, followed by
  `SET r.relationType = ...`. A pair then always has exactly one relationship, even if
  ESCO changes essential to optional in a later version.
- **Batch size 1,000.** One transaction per batch keeps the memory per transaction
  small. Fewer, bigger transactions would also work, and per-row transactions would be
  very slow (126,051 network round trips for `REQUIRES_SKILL` alone).
- **Error handling: fail loudly.**
  - Any exception stops the script with exit code 1.
  - Skipping bad rows silently would hide problems, and Phase 1 showed 0 broken
    references, so any error is unexpected.
  - Because the import is idempotent, recovery is simply "fix and run again".
  - `scripts/verify_import.py` compares every count with the CSVs afterwards, so a
    silently missing relationship would also be caught.

## Decision
Option 3: the Python driver with `UNWIND` batches of 1,000, `MERGE` on `uri`, and
fail-loudly error handling. Duplicate URIs are resolved by keeping the row with the
latest `modifiedDate`. Empty strings are stored as missing properties (null), not as `''`.

## Consequences
- **Positive:**
  - Idempotent (verified: a second run gives identical counts and 24/24 checks pass).
  - Simple to explain.
  - No Docker changes needed.
- **Negative:**
  - The host needs Python and the `neo4j` driver.
  - Slower than bulk tools.
- **Risks:** labels cannot be parameters in Cypher, so they are put into the query
  string. Only values from a fixed whitelist (`LABELS`) are used, so no CSV content can
  inject Cypher.

## When I Would Choose Differently
- For tens of millions of rows I would use `neo4j-admin database import` (offline, very
  fast) for the first load, and `LOAD CSV` or Kafka/CDC for incremental updates.
