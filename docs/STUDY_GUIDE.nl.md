# Studiegids — Skills Graph Project

> Voorbereidingsdocument voor de projectpresentatie en het technisch interview.
> Deze gids is geschreven op basis van het werkelijke, afgeronde project — niet vanuit theorie.

---

## Inhoudsopgave

1. [De Pitch & Presentatie-opzet](#1-de-pitch--presentatie-opzet)
   - 1.1 Tweeминuten-pitch
   - 1.2 Tienminuten-presentatieopzet

2. [Architectuur](#2-architectuur)
   - 2.1 Overzicht op hoog niveau
   - 2.2 Componentdiagram
   - 2.3 Dataflow: Related Skills query (gerelateerde vaardigheden)
   - 2.4 Dataflow: Skill Gap query (vaardigheidskloof)
   - 2.5 Dataflow: Learning Path query (leerpad)

3. [Technologie-verdiepingen](#3-technologie-verdiepingen)
   - 3.1 Neo4j — graph database (grafendatabank)
   - 3.2 Python & FastAPI
   - 3.3 Pydantic
   - 3.4 PostgreSQL (benchmark)
   - 3.5 Docker & Docker Compose
   - 3.6 React, Vite & TypeScript
   - 3.7 Cytoscape.js
   - 3.8 Recharts
   - 3.9 Ruff, ESLint & Prettier
   - 3.10 GitHub Actions CI (continuous integration)
   - 3.11 pytest

4. [Belangrijke beslissingen & afwegingen](#4-belangrijke-beslissingen--afwegingen)
   - 4.1 Overzichtstabel van ADRs (Architecture Decision Records)
   - 4.2 Gedetailleerde bespreking per beslissing

5. [Cypher & graph-concepten](#5-cypher--graph-concepten)
   - 5.1 Wat is een graph database?
   - 5.2 Nodes (knooppunten), relationships (relaties), properties (eigenschappen), labels
   - 5.3 Cypher-basisbegrippen
   - 5.4 Pattern matching (patroonherkenning)
   - 5.5 Variable-length paths (paden met variabele lengte)
   - 5.6 shortestPath (kortste pad)
   - 5.7 Indexes (indexen) en constraints (beperkingen)
   - 5.8 MERGE vs CREATE
   - 5.9 Geannoteerde voorbeelden uit dit project

6. [Benchmark](#6-benchmark)
   - 6.1 Methodologie
   - 6.2 Samenvatting van de resultaten
   - 6.3 Wat de resultaten wel en niet bewijzen

7. [Docker & Compose uitgelegd](#7-docker--compose-uitgelegd)
   - 7.1 Dockerfile (backend) — regel per regel
   - 7.2 Dockerfile (frontend) — regel per regel
   - 7.3 docker-compose.yml — regel per regel

8. [CI-pipeline uitgelegd](#8-ci-pipeline-uitgelegd)
   - 8.1 Workflow-bestand stap voor stap
   - 8.2 Wat elke stap doet

9. [Vragenbank (≥60 vragen)](#9-vragenbank)
   - 9.1 Basiskennis & projectoverzicht
   - 9.2 Graph databases & Neo4j
   - 9.3 Neo4j vs SQL / benchmark
   - 9.4 API-ontwerp
   - 9.5 Algoritmen (vaardigheidskloof, leerpad)
   - 9.6 Docker & infrastructuur
   - 9.7 Testen & CI
   - 9.8 Frontend
   - 9.9 Afwegingen & ontwerpbeslissingen
   - 9.10 "Wat zou je anders doen?"
   - 9.11 "Wat ging er mis?"
   - 9.12 Strikvragen

10. [Beperkingen & toekomstig werk](#10-beperkingen--toekomstig-werk)

11. [Spiekbriefje](#11-spiekbriefje)

12. [Zelftest (20 vragen)](#12-zelftest)
    - Vragen
    - Antwoorden (verborgen)

---

*Dit document wordt geschreven in Fase 12, nadat het project is afgerond. Alle inhoud is gebaseerd op de werkelijke implementatie, niet op geplande specificaties.*
