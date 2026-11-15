# Study Guide — Skills Graph Project

> Exam-preparation document for the project presentation and technical interview.
> This guide is written from the real, completed project — not from theory.

---

## Table of Contents

1. [The Pitch & Presentation Outline](#1-the-pitch--presentation-outline)
   - 1.1 Two-Minute Pitch
   - 1.2 Ten-Minute Presentation Outline

2. [Architecture](#2-architecture)
   - 2.1 High-Level Overview
   - 2.2 Component Diagram
   - 2.3 Data Flow: Related Skills Query
   - 2.4 Data Flow: Skill Gap Query
   - 2.5 Data Flow: Learning Path Query

3. [Technology Deep Dives](#3-technology-deep-dives)
   - 3.1 Neo4j — Graph Database
   - 3.2 Python & FastAPI
   - 3.3 Pydantic
   - 3.4 PostgreSQL (Benchmark)
   - 3.5 Docker & Docker Compose
   - 3.6 React, Vite & TypeScript
   - 3.7 Cytoscape.js
   - 3.8 Recharts
   - 3.9 Ruff, ESLint & Prettier
   - 3.10 GitHub Actions CI
   - 3.11 pytest

4. [Key Decisions & Trade-offs](#4-key-decisions--trade-offs)
   - 4.1 Summary Table of ADRs
   - 4.2 Detailed Discussion of Each Decision

5. [Cypher & Graph Concepts](#5-cypher--graph-concepts)
   - 5.1 What Is a Graph Database?
   - 5.2 Nodes, Relationships, Properties, Labels
   - 5.3 Cypher Basics
   - 5.4 Pattern Matching
   - 5.5 Variable-Length Paths
   - 5.6 shortestPath
   - 5.7 Indexes and Constraints
   - 5.8 MERGE vs CREATE
   - 5.9 Annotated Examples from This Project

6. [Benchmark](#6-benchmark)
   - 6.1 Methodology
   - 6.2 Results Summary
   - 6.3 What the Results Prove and Don't Prove

7. [Docker & Compose Explained](#7-docker--compose-explained)
   - 7.1 Dockerfile (Backend) — Line by Line
   - 7.2 Dockerfile (Frontend) — Line by Line
   - 7.3 docker-compose.yml — Line by Line

8. [CI Pipeline Explained](#8-ci-pipeline-explained)
   - 8.1 Workflow File Walkthrough
   - 8.2 What Each Step Does

9. [Question Bank (≥60 Questions)](#9-question-bank)
   - 9.1 Basics & Project Overview
   - 9.2 Graph Databases & Neo4j
   - 9.3 Neo4j vs SQL / Benchmark
   - 9.4 API Design
   - 9.5 Algorithms (Skill Gap, Learning Path)
   - 9.6 Docker & Infrastructure
   - 9.7 Testing & CI
   - 9.8 Frontend
   - 9.9 Trade-offs & Design Decisions
   - 9.10 "What Would You Do Differently?"
   - 9.11 "What Went Wrong?"
   - 9.12 Trap Questions

10. [Limitations & Future Work](#10-limitations--future-work)

11. [Cheat Sheet](#11-cheat-sheet)

12. [Self-Test (20 Questions)](#12-self-test)
    - Questions
    - Answers (Hidden)

---

*This document will be written in Phase 12 after the project is complete. All content will be based on the real implementation, not planned specifications.*
