# Studiegids — ESCO Skills Graph (interview TechWolf, vrijdag 27 november 2026)

> Alles hieronder komt uit de repo: code, ADR-001 t/m ADR-011, `docs/BUILD_LOG.md`, `docs/BENCHMARK.md`.
> Waar iets **niet** uit de repo te halen is, staat **[NIET IN DE REPO]**. Bereid dat zelf voor of zeg het eerlijk.
> Stand: backend fases 1–7 klaar, CI groen. Frontend (fases 8–10) is nog niet gebouwd.

---

## 1. Pitches

### 30 seconden
Ik heb de Europese ESCO-dataset, met 3.039 beroepen en 13.939 skills, in een graph database (Neo4j) gezet en er een API rond gebouwd. Die beantwoordt drie vragen: welke skills horen bij elkaar, welke skills mis je voor een beroep, en in welke volgorde leer je die het best. Daarnaast heb ik gemeten of een graph database hier echt sneller is dan PostgreSQL. Het eerlijke antwoord: alleen voor de zwaarste query.

### 2 minuten
- **Data.** ESCO is de Europese classificatie van beroepen en skills. Ik heb versie 1.2.1 geïmporteerd: 18.237 knopen en 156.336 relaties. De belangrijkste relatie is "beroep vereist skill" (126.051 keer).
- **Eerste ontdekking.** De directe skill-skill-relaties van ESCO zijn dun: maar 40,5% van de skills heeft er één, en die relaties hebben een richting ("skill A heeft kennis B nodig"). Het oorspronkelijke plan ging uit van symmetrische relaties. Dat klopte niet, dus ik heb het model aangepast.
- **Oplossing.** Een tweede bron van verwantschap: co-occurrence. Twee skills zijn verwant als dezelfde beroepen ze vragen. Ik reken dat uit op het moment van de query, met Jaccard. Om generieke skills zoals "manage staff" eruit te filteren, moet een paar minstens 2 beroepen delen en een Jaccard van minstens 0,2 hebben. Die drempel heb ik uit de echte verdeling gekozen. Daarmee heeft 71% van de skills verwante skills, in plaats van 40,5%.
- **API.** FastAPI met:
  - zoeken naar skills en beroepen;
  - verwante skills (`source=esco|cooccurrence|both`);
  - skill gap (wat heb je, wat mis je voor een beroep);
  - leerpad (eerst essential; daarbinnen eerst wat via ESCO ≤ 2 hops dicht bij je kennis ligt, dan co-occurrence, dan de rest);
  - een graph-neighbourhood voor de latere frontend.
- **Benchmark.** Neo4j tegenover PostgreSQL op dezelfde data, met gecontroleerd identieke resultaten. PostgreSQL wint de dunne RELATED_TO-traversals; Neo4j wint co-occurrence voor grote skills. Mijn conclusie is dus niet "graph is altijd sneller", maar: Neo4j wint waar het werk groeit met de buurt van een knoop, en de queries zijn veel korter en minder fragiel.
- **Kwaliteit.**
  - 139 tests in vier lagen, waaronder end-to-end tests op een kleine testgraaf die ook in CI draaien;
  - 97% coverage;
  - elke keuze vastgelegd in een ADR.

---

## 2. Architectuur en dataflow (eenvoudig)

```
ESCO CSV's (manueel gedownload, v1.2.1, Engels)
   │  scripts/download_esco.py   controleert bestanden + kolommen
   │  scripts/inspect_esco.py    datakwaliteit (16 checks)
   ▼
scripts/import_neo4j.py   (Python-driver, batches van 1.000, MERGE → idempotent)
   ▼
Neo4j 5.26.33  ── knopen: Occupation, Skill, ISCOGroup, SkillGroup
               ── relaties: REQUIRES_SKILL, RELATED_TO, BROADER_THAN, PART_OF
   ▼
FastAPI (backend/app)
   routers/   HTTP: validatie (422), statuscodes, foutformaat
   services/  logica + Cypher (geen HTTP)
   database.read()   één leesfunctie, session.run (ADR-011)
   ▼
JSON via http://localhost:8000/api/v1/...  (Swagger op /docs)
   ▼
Eindgebruiker (straks de React-frontend; nu Swagger/curl)

Apart: PostgreSQL 16 met dezelfde data, alleen voor de benchmark (scripts/import_postgres.py, run_benchmark.py)
```

**Eén request, stap voor stap** (bijvoorbeeld de skill gap):
1. **Validatie:** FastAPI controleert de body (geldige ESCO-URI's, maximaal 500 skills). Fout → 422.
2. **Driver:** `Depends(get_driver)` geeft de ene Neo4j-driver die bij het opstarten (in de lifespan) is gemaakt.
3. **Service:** de service kijkt of het beroep en de skills bestaan (404 als dat niet zo is), haalt de vereiste skills op met Cypher, en rekent de doorsnede en het verschil uit in Python.
4. **Antwoord:** de router geeft een Pydantic-model terug, dat als JSON in camelCase verstuurd wordt.

---

## 3. De ADR's in het kort

| ADR | Probleem | Gekozen | Afgewezen | Anders kiezen als… |
|---|---|---|---|---|
| 001 Neo4j | Database voor graafqueries | Neo4j Community 5.x | PostgreSQL (wordt de baseline), ArangoDB, Memgraph | Miljoenen knopen + schaal → AuraDB/Neptune. Alleen ondiepe queries + SQL-team → PostgreSQL. **Let op:** de oorspronkelijke tekst zei "CTE's traag vanaf diepte 3" en "TechWolf gebruikt het". Het eerste is weerlegd door mijn benchmark, het tweede is niet onderbouwd (zie de update in de ADR). |
| 002 FastAPI | Python-webframework | FastAPI (validatie, Swagger, type hints) | Flask (geen validatie/docs), Django REST (te zwaar) | Groot Django-team → DRF. 1–2 endpoints → Flask. |
| 003 ESCO-versie | Welke snapshot | v1.2.1, Engels, CSV | Oudere versie, RDF/TTL | Meertalig of linked data nodig → RDF met een RDF-library. |
| 004 Co-occurrence | ESCO-relaties te dun (40,5%) | Co-occurrence bij de query berekenen, Jaccard ≥ 0,2 én ≥ 2 gedeelde beroepen | Ruwe telling (generieke skills winnen), alleen een minimum, alleen Jaccard (zeldzame paren krijgen 1,0), PMI/cosine, opgeslagen edges, hiërarchie | Gedragsdata beschikbaar → gewichten leren of embeddings. Latency-probleem → edges vooraf berekenen. |
| 005 Richting | ESCO-relatie blijkt gericht | Opslaan zoals in ESCO; zonder richting bevragen | Beide richtingen opslaan (verzint data), twee relatietypes | Voorkennis respecteren → richting gebruiken + topologische sortering. |
| 006 Import | ~170k rijen idempotent laden | Python-driver, `UNWIND`-batches van 1.000, `MERGE`, stoppen bij een fout | `LOAD CSV` (bestanden moeten in de container), `neo4j-admin import` (alleen in een lege database) | Tientallen miljoenen rijen → `neo4j-admin import`. |
| 007 Skill gap | Waar vergelijken, hoe valideren | Cypher haalt op, Python vergelijkt; onbekende URI → 404; 0 van 0 → `null` | Eén grote Cypher-query, onbekende stil negeren, 0% of 100% | Gap voor alle 3.039 beroepen tegelijk → één Cypher-aggregatie. |
| 008 Leerpad | Twee bronnen, verschillende eenheden | Tiers: ESCO ≤ 2 hops → co-occurrence → none; twee gebundelde queries | Alleen ESCO (te dun), één gecombineerde score (arbitrair gewicht), topologische sortering | Leerdata beschikbaar → ranking leren. Dichte voorkennisgraaf → topologische sortering. |
| 009 Benchmark | Eerlijk Neo4j vs PostgreSQL | Wall-clock aan de clientkant, skills per grootteklasse, identieke resultaten gecontroleerd, query plans nagekeken | Interne timings, willekeurige skills, ongecontroleerde SQL | Productiebeslissing → doelhardware, gelijktijdige clients, getunede configuratie. |
| 010 Tests | Ook de Cypher testen, zonder ESCO-data in CI | 4 lagen: unit (fake driver), API (monkeypatch), echte Neo4j met een testgraaf (ook in CI), ESCO-data lokaal | Alleen mocks, Testcontainers (nieuwe library), alleen de dev-database | Veel services tegelijk → Testcontainers. |
| 011 `session.run` | Vaste kost per query | Auto-commit `session.run` | `execute_query` (retries, maar duurder), `execute_read` | Cluster of schrijfqueries → managed transacties met retries. |

---

## 4. Waarschijnlijke vragen met een model-antwoord

**Waarom een graph database?**
> Mijn data is een netwerk: beroepen vereisen skills, skills verwijzen naar skills. Mijn queries volgen paden: "skills via gedeelde beroepen", "binnen 2 hops". In Cypher is dat 6 tot 11 regels; dezelfde resultaten in SQL waren 24 tot 29 regels, en mijn eerste SQL-versie was door een foute schatting van de planner 2,6 tot 4,6 keer te traag. Maar ik zeg erbij: op snelheid wint Neo4j bij mij alleen de zware co-occurrence-query. Op de dunne RELATED_TO-graaf was PostgreSQL sneller.

**Wat is Jaccard, en waarom die drempel?**
> Jaccard = overlap gedeeld door unie: gedeelde beroepen / (beroepen van A + beroepen van B − gedeelde). Een generieke skill zoals "manage staff" (334 beroepen) heeft een grote unie met alles, dus een lage score. Ik heb een raster van drempels doorgerekend op de echte data. Met minstens 2 gedeelde beroepen en Jaccard ≥ 0,2 heeft 71% van de skills resultaten, met een mediaan van 13 en een maximum van 87. Waarom 2? 62% van de paren deelt maar 1 beroep, en dat is toeval. Waarom 0,2 en niet 0,1? 0,1 geeft maar 2,1 procentpunt meer dekking, maar dubbel zo lange lijsten. Het blijft een keuze, geen absolute waarheid.

**Waarom bereken je co-occurrence op het moment van de query?**
> Dan blijft de database 100% ESCO-data, en hoef ik geen afgeleide relaties synchroon te houden. Het is snel genoeg: een paar tot een paar tientallen milliseconden. Als het te traag zou worden, zou ik de relaties vooraf berekenen bij de import.

**Hoe werkt de prioriteit in het leerpad?**
> Eerst essential, dan optional. Daarbinnen drie niveaus: een ESCO-pad van hoogstens 2 hops naar iets wat je kent, dan co-occurrence met iets wat je kent, dan "none". Binnen een niveau sorteer ik op minder hops of een hogere Jaccard, en dan op naam, zodat het resultaat altijd hetzelfde is. Hops en Jaccard vergelijk ik nooit rechtstreeks, want het zijn andere eenheden. Eerlijk punt: voor het profiel Python + JavaScript + SQL + computer programming had geen enkele essential skill een ESCO-pad. Zonder co-occurrence zou het leerpad daar niets kunnen zeggen.

**Waarom de skill gap in Python en niet in Cypher?**
> Cypher haalt de vereiste skills op (maximaal 178 per beroep). Python doet de doorsnede en het verschil van twee sets, in ongeveer 20 regels, en die test ik zonder database. Eén grote Cypher-query zou één round trip besparen, maar is moeilijker te lezen en alleen met een database te testen. Als ik de gap voor alle beroepen tegelijk moest berekenen, zou ik het wel in Cypher doen.

**Vertel over je benchmark.**
> Twee queries: co-occurrence (de hoofdbenchmark) en de RELATED_TO-traversal op diepte 1 tot 4. Per grootteklasse 3 skills met een vaste seed, telkens 10 opwarmruns en 100 metingen, plus 3 koude rondes na een herstart van de containers. Ik rapporteer mediaan en p95. Vóór elke meting controleer ik dat beide databases exact dezelfde rijen teruggeven.
>
> Resultaat in Phase 6: Neo4j is 1,24× sneller voor co-occurrence bij grote skills (18,9 tegenover 23,5 ms). PostgreSQL is 1,5 tot 2× sneller bij RELATED_TO, vooral door de vaste kost per query (4,45 tegenover 1,12 ms). Een koude start van Neo4j kost 0,2 tot 1,7 seconde.

**Wat zijn de beperkingen van je benchmark?**
> Eén laptop met Docker Desktop, één client zonder gelijktijdige requests, 9 skills per benchmark, een kleine dataset en standaardinstellingen. PostgreSQL gebruikt tekst-URI's als sleutel; met gehele getallen zou het waarschijnlijk sneller zijn. "Koud" is niet volledig koud, want de cache van de VM blijft bewaard. En tussen twee sessies was de hele machine sneller: in Phase 7 werd ook PostgreSQL sneller zonder dat er iets veranderde. Daarom vergelijk ik alleen runs die direct na elkaar gedraaid zijn.

**Hoe test je?**
> Vier lagen:
> - unit-tests met een nep-driver (48);
> - API-tests waarbij de services vervangen zijn (63);
> - end-to-end tests op een echte Neo4j met een zelfgemaakte graaf van 7 skills en 4 beroepen, waarvan elke verwachte waarde met de hand te berekenen is (12, ook in CI);
> - tests op de echte ESCO-data, alleen lokaal (16).
>
> Coverage 97%, en CI faalt onder 80%. De testgraaf weigert een database met echte data leeg te maken.

**Wat zou je anders doen?**
> - De frontend en de studiegids eerder plannen.
> - De benchmark op aparte hardware draaien, met gelijktijdige clients en gehele getallen als sleutels.
> - Co-occurrence valideren met echte gebruikers, of vergelijken met embeddings.
> - De PostgreSQL-image ook vastzetten.
> - De aannames in ADR-001 meteen als hypothese labelen in plaats van als feit.

**Waarom slaan generieke skills geen co-occurrence op?**
> Dat doen ze niet slecht, dat is bewust. "use different communication channels" zit in 340 beroepen; elke Jaccard ermee blijft onder 0,2. Het gevolg: een vraag naar skills die verwant zijn aan zo'n skill geeft 0 co-occurrence-resultaten. Dat staat gedocumenteerd.

**Hoe ga je om met slechte input?**
> Een verkeerd URI-formaat, een te grote lijst of `depth=9` geven een 422 met de foute velden. Een geldig maar onbestaand ID geeft 404, Neo4j onbereikbaar geeft 503, en een onverwachte fout geeft 500 zonder interne details (wel gelogd met traceback). Alle fouten hebben hetzelfde formaat: `{"detail", "status_code"}`.

**Wat is idempotent aan je import?**
> `MERGE` op de unieke uri, `MERGE` voor relaties, `IF NOT EXISTS` voor het schema. Een tweede run gaf exact dezelfde aantallen en 24/24 checks.

**Hoe hangt dit samen met wat TechWolf doet?**
> **[NIET IN DE REPO]** Zoek zelf op wat TechWolf publiek vertelt over hun product en hun gebruik van ESCO of skills-graphs. Beweer niet dat ze Neo4j gebruiken: dat is nergens onderbouwd.

---

## 5. Beperkingen en zwakke punten (en hoe ik ze zelf benoem)

| Zwak punt | Zo zeg ik het |
|---|---|
| ESCO skill-skill-graaf is dun: 40,5% dekking, 631 losse componenten | "Dat was mijn grootste ontdekking in fase 1. Daarom kwam co-occurrence erbij." |
| Generieke skills krijgen geen co-occurrence-resultaten | "Bewust gevolg van Jaccard; ik toon dan alleen de ESCO-relaties." |
| Co-occurrence = "samen gevraagd", niet "inhoudelijk gelijk" (Python ↔ SAP R3) | "Het is een statistisch signaal, geen semantiek; daarom staan ESCO-resultaten eerst." |
| Drempels 2 / 0,2 zijn een keuze, niet gevalideerd met gebruikers | "Gekozen uit de verdeling, niet getest met echte gebruikers." |
| Leerpad is een heuristiek, een vlakke lijst, geen voorkennisvolgorde | "Het zegt waar je best begint, niet wat je eerst móét kennen." |
| Een essential skill zonder verbinding komt vóór een optional ESCO-skill | "Bewust: essential weegt zwaarder; het is gedocumenteerd in ADR-008." |
| Benchmark: één laptop, één client, 9 skills, kleine dataset, standaardinstellingen | "Het zijn indicaties voor déze data, geen algemene uitspraak." |
| Neo4j wint alleen de grote co-occurrence | "Ik verkoop Neo4j op expressiviteit en op die workload, niet op snelheid in het algemeen." |
| Neo4j koude start 0,2–1,7 s | "Relevant voor serverless; daar zou PostgreSQL beter passen." |
| `session.run` zonder automatische retry | "Bewuste afweging (ADR-011); de client krijgt een 503 en kan opnieuw proberen." |
| Geen authenticatie, rate limiting of caching; CORS alleen voor localhost | "Bewust buiten scope; nodig vóór productie." |
| Alleen Engels | "ADR-003: meertalig zou de RDF-download vragen." |
| Frontend nog niet gebouwd | "De backend en de meting gingen voor; de frontend is de volgende stap." |
| PostgreSQL-image niet vastgezet | "De tag 16.16-alpine was een andere build dan de gemeten image." |
| ESCO-datatests niet in CI | "Die data staat niet in git; in CI test ik met de testgraaf." |
| Zoeken op alleen "software" zet "software tester" vóór "software developer" | "Gelijke score bij één woord; dan wint de kortste naam." |
| ESCO-data heeft kleine fouten: 25 dubbele URI's, 5 skills zonder type | "Gevonden in fase 1 en bij de import opgeschoond." |
| ADR-001 bevatte aannames die de benchmark weerlegde | "Ik heb de ADR achteraf aangevuld met de gemeten realiteit." |

---

## 6. Cijfers om te kennen

**Data (ESCO v1.2.1)**

| Wat | Aantal |
|---|---|
| Beroepen / skills | 3.039 / 13.939 |
| ISCO-groepen / skill-groepen | 619 / 640 |
| Knopen in Neo4j | 18.237 |
| Relaties | 156.336 |
| REQUIRES_SKILL | 126.051 (67.600 essential, 58.451 optional) |
| RELATED_TO | 5.818 (5.629 optional, 189 essential) |
| BROADER_THAN / PART_OF | 20.819 / 3.648 |
| Skills met ≥ 1 ESCO-relatie | 5.650 (40,5%) |
| Grootste component | 2.724 skills; 631 componenten |
| Skills met ≥ 1 co-occurrence (2 / 0,2) | 9.890 (71,0%); mediaan 13, max 87 |
| Skillparen met ≥ 1 gedeeld beroep | 1.369.202 (62% deelt er maar 1) |
| Skills per beroep | mediaan 37, max 178 |
| Beroepen per skill | mediaan 4, max 340 |
| Beroepen zonder optional skills | 182 |
| "software developer" | 24 essential + 84 optional |

**Import**
- Eerste run 22,7 s, tweede run 11,6 s met identieke aantallen.
- PostgreSQL-import ~15 s, aantallen gelijk aan Neo4j.

**Benchmark Phase 6 (warm, mediaan)**

| Query | Neo4j | PostgreSQL | Sneller |
|---|---|---|---|
| Co-occurrence groot | 18,9 ms | 23,5 ms | Neo4j, 1,24× |
| Co-occurrence middel | 8,7 ms | 6,8 ms | PostgreSQL |
| Co-occurrence klein | 6,7 ms | 3,4 ms | PostgreSQL |
| RELATED_TO, diepte 1–4 | 5,0–9,0 ms | 2,8–5,6 ms | PostgreSQL, 1,5–2× |

- Vaste kost per lege query: Neo4j `execute_query` 4,45 ms, `session.run` 2,68 ms, PostgreSQL 1,12 ms.
- Koude start Neo4j: 0,2–1,7 s; PostgreSQL koud: mediaan ≤ 46 ms.
- Na ADR-011 (A/B-runs direct na elkaar): RELATED_TO 1,0–1,3× in het voordeel van PostgreSQL, co-occurrence middel gelijkspel, co-occurrence groot 1,48× in het voordeel van Neo4j.

**Leerpad**
- 104 ontbrekende skills in 229 ms.
- Grootste beroep (178 skills) in 228 ms.

**Tests**
- 139 tests: 48 unit, 63 API, 12 testgraaf, 16 ESCO.
- Coverage 97%; CI faalt onder 80%.
- CI: 123 passed, 16 skipped (de ESCO-tests).

---

## 7. Demo-script (Swagger UI: http://localhost:8000/docs)

**Vooraf (thuis, de dag ervoor):**
- `docker compose up -d` draaien en de data controleren met `python scripts/verify_import.py` (24/24).
- Elke stap hieronder één keer uitvoeren: zo is Neo4j warm (de eerste query na een herstart kost ~0,7 s) en weet je zeker dat het werkt.
- **[NIET GETEST]** Ik heb de endpoints alleen met curl getest, nooit door Swagger UI te klikken. Test zelf of Swagger de URI in het pad correct doorgeeft (plak de volledige URI in het veld `skill_uri`).

URI's die je nodig hebt:
- Python: `http://data.europa.eu/esco/skill/ccd0a1d9-afda-43d9-b901-96344886e14d`
- software developer: `http://data.europa.eu/esco/occupation/f2b15a0e-e65a-438a-affb-29b9d50b77d1`
- Meest generieke skill (340 beroepen): `http://data.europa.eu/esco/skill/415abd43-e8e5-4643-b5da-5f11307af57a`

| # | Endpoint en invoer | Verwacht (gemeten) | Wat ik zeg |
|---|---|---|---|
| 1 | `GET /api/v1/health` | `"status": "healthy"` | "Docker Compose: Neo4j, PostgreSQL en de API." |
| 2 | `GET /skills/search?q=python` | "Python (computer programming)" bovenaan | "Full-text index; mijn invoer wordt geëscaped, zodat ook 'c++' werkt." |
| 3 | `GET /skills/{Python}/related?source=esco&depth=1` | 1 resultaat: "use scripting programming" | "Dit is de dunheid van ESCO." |
| 4 | Zelfde, met `depth=4` | 23 resultaten | "Zoeken in beide richtingen; de richting staat wel opgeslagen." |
| 5 | `…/related?source=cooccurrence` | 78 resultaten, C++ bovenaan (46 gedeeld, Jaccard 0,92) | "Berekend bij de query over 126.051 relaties." |
| 6 | `…/related?source=both&depth=2` | JavaScript gemarkeerd als `both` (Jaccard 0,746) | "ESCO eerst, want dat is gecureerd; daarna co-occurrence." |
| 7 | Generieke skill, `source=cooccurrence` | 0 resultaten | "Bewust: Jaccard filtert generieke skills weg." |
| 8 | `GET /occupations/search?q=software developer` | software developer (ISCO 2512) bovenaan | — |
| 9 | `POST /skill-gap` met body `{"occupationUri": "<software developer>", "currentSkillUris": ["<Python>"]}` | essential 0/24 (0,0%), optional 1/84 (1,2%) | "Cypher haalt de skills op, Python doet het setwerk." |
| 10 | `POST /learning-path`, zelfde body | Nr. 1: "computer programming", 2 hops via ESCO. Nrs. 2–3 via co-occurrence | "Essential eerst, dan de tiers; elke rij heeft een reden." |
| 11 | `GET /skills/{Python}/neighbourhood?depth=2&limit=20` | 20 knopen, 19 randen | "Klaar voor de frontend-graaf." |
| 12 | `…/related?depth=9` | 422 met `"field": "query.depth"` | "Eén foutformaat voor alle fouten." |

**Afsluiter:** toon `docs/BENCHMARK.md` sectie 4 en zeg in één zin: "Neo4j wint alleen waar het werk groeit; op de dunne traversals wint PostgreSQL. Zo heb ik het ook opgeschreven."

---

## 8. Zinnen om ruimte te nemen

- "Goede vraag. Mag ik even nadenken over hoe ik dat in mijn project heb aangepakt?"
- "Dat heb ik niet gemeten. Wat ik wel gemeten heb, is …"
- "Ik weet het niet zeker. Mijn verwachting is …, en zo zou ik het testen: …"
- "Dat valt buiten wat ik gebouwd heb, maar in mijn ADR staat waarom ik het niet deed: …"
- "Mag ik de vraag herhalen, om zeker te zijn dat ik ze goed begrijp?"
- "Daar heb ik bewust een afweging gemaakt; het nadeel is …"
- "Dat is een zwak punt van mijn project, en zo zou ik het oplossen: …"
- "Ik toon het liever even dan dat ik het uitleg." (Swagger of het ADR openen.)

---

## Niet onderbouwd door de repo: zelf voorbereiden
- Wat TechWolf precies doet en hoe het dit soort data gebruikt.
- Of de demo via Swagger UI werkt (alleen curl is getest).
- Een live run van de frontend: die bestaat nog niet.
